-- The Settings window (UI revamp batch 13, audit H4): every setting of the client and the game in one kit window with a
-- side rail, in place of the base Options window and the settings windows of Sound, Accessibility, Damage Numbers, Buff
-- Bar, Layout options and Performance.
--   Client  General, Graphics and Interface mirror the pages of the base Options window (client_settings) in kit
--           controls (optionsmirror.lua plans the rows from ChaosRmlForm.collect, client_chaos_rmlform). The base window
--           stays the store: a change goes through the base widget's own setter or click, so setTempOption, the auto
--           apply and every saved key work as before, and the page reads the base widgets back after each change. A part
--           with a list or tabs (the HUD presets) has a button to the classic window. Hotkeys lists the hotkey pages of
--           the base window (key capture: the classic window) and the hotkey window (game_hotkeys).
--   Game    Sound, Accessibility, Damage Numbers, Buff Bar, Layout and Controller (O1118) are built here by their own modules (the host API
--           below); Performance is drawn here from ChaosPerf (client_chaos_perf loads before this module).
-- client_settings opens its window through openOptions (the hub menu, the hotkeys, toggleShortcuts): the hook sends it
-- here, a hotkey page still opens the classic window. Closing the Settings window applies what is pending
-- (client_settings.closeOptions), as the base window's close does.
-- The search field above the page (O1260) finds an option of any page: optionssearch.lua matches, the entries come from
-- the same rows the pages are drawn from; a click on a result opens its page on the option.
-- Host API (modules.client_chaos_options), for the page modules:
--   settingsPage(key)                  the page widget of a rail entry ('sound' | 'access' | 'numbers' | 'buffs' | 'layout' | 'gamepad')
--   registerPage(key, hooks) / unregisterPage(key, hooks)   {onShow = function() end, onHide = function() end}
--   openSettings(key) / closeSettings() / isSettingsOpen(key) / toggle() / openHotkeys() / rail(key)
--   isHooked()                         the base window's openOptions sends here (client_chaos_rmloptions then stays out)

local M = OptionsMirror
local S = OptionsSearch

local PAGE = {
  general = 'pageGeneral', graphics = 'pageGraphics', interface = 'pageInterface', hotkeys = 'pageHotkeys',
  sound = 'pageSound', access = 'pageAccess', numbers = 'pageNumbers', buffs = 'pageBuffs', layout = 'pageLayout',
  gamepad = 'pageGamepad', perf = 'pagePerf',
}
local RAIL = {
  general = 'railGeneral', graphics = 'railGraphics', interface = 'railInterface', hotkeys = 'railHotkeys',
  sound = 'railSound', access = 'railAccess', numbers = 'railNumbers', buffs = 'railBuffs', layout = 'railLayout',
  gamepad = 'railGamepad', perf = 'railPerf',
}
-- the pages built by other modules: what the empty state says when the module is missing
local OWNED = {
  sound = 'Game sound is not loaded.',
  access = 'Accessibility is not loaded.',
  numbers = 'Damage numbers are not loaded.',
  buffs = 'The buff bar is not loaded.',
  layout = 'The hotbar and the floating chat are not on this device.',
  gamepad = 'Controllers are not on this device.',
}

local window
local current = 'general'
local pageHooks = {}
local bindings = {}     -- mirrored page key -> list of {kind, base, mirror, label, labelBase}
local heads = {}        -- base page id -> the section title on its mirrored page
local searching = false -- the results are shown in place of the page `current`
local searchIndex       -- the entries of every page while searching
local found, foundEvent -- the frame round the option a result led to
local syncing = false
local refreshEvent
local original, hooked
local hookTries, hookEvent = 0, nil

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function warn(where, err)
  g_logger.warning('[options] ' .. where .. ': ' .. tostring(err))
end

local function base()
  return modules and modules.client_settings
end

local function textOf(w)
  local t = w and w.getText and w:getText() or ''
  return t ~= nil and tostring(t) or ''
end

local function translateLabel(text)
  local label, delay = text:match('^(.-: )(%d+) ms$')
  if delay then return tr(label .. '%d ms', tonumber(delay)) end
  return tr(text)
end

local function pageWidget(key)
  if not alive(window) or not PAGE[key] then return nil end
  return window:recursiveGetChildById(PAGE[key])
end

local function runHook(key, name)
  local h = pageHooks[key]
  if h and type(h[name]) == 'function' then
    local ok, err = pcall(h[name])
    if not ok then warn(key .. ' ' .. name, err) end
  end
end

-- ---------------------------------------------------------------- mirrored pages (General, Graphics, Interface)
-- the samples of the number font option in the font and colour of the choice, drawn again only when it changes (O1204)
local function drawNumberPreview(b)
  local mode = b.base.currentIndex
  local ds = modules and modules.game_damagescatter
  if b.shown == mode or not ds or not ds.numberFontPreview then return end
  local rows, hint = ds.numberFontPreview(mode)
  b.mirror:destroyChildren()
  for _, r in ipairs(rows) do
    local cell = g_ui.createWidget('SetNumberCell', b.mirror)
    if r.font then cell.number:setFont(r.font) end
    cell.number:setColor(r.colour)
    cell.number:setText(r.text)
    cell.caption:setText(tr(r.label))
  end
  b.hint:setText(tr(hint))
  b.shown = mode
end

local function refreshOne(b)
  local src, m = b.base, b.mirror
  if not alive(src) or not alive(m) then return end
  if b.kind == 'preview' then return drawNumberPreview(b) end
  if b.kind == 'check' then
    m:setChecked(src:isChecked())
    m:setText(translateLabel(textOf(src)))
  elseif b.kind == 'range' then
    m:setValue(src:getValue())
  elseif b.kind == 'select' then
    local idx = src.currentIndex
    if idx and m.currentIndex ~= idx then m:setCurrentIndex(idx, true) end
  elseif b.kind == 'input' then
    if m:getText() ~= textOf(src) then m:setText(textOf(src)) end
  elseif b.kind == 'button' then
    m:setText(translateLabel(textOf(src)))
  end
  m:setEnabled(src:isEnabled())
  if b.label and alive(b.label) and alive(b.labelBase) then b.label:setText(translateLabel(textOf(b.labelBase))) end
end

local function refreshPage(key)
  local list = bindings[key]
  if not list then return end
  syncing = true
  for _, b in ipairs(list) do
    local ok, err = pcall(refreshOne, b)
    if not ok then warn('sync', err) end
  end
  syncing = false
end

-- after a change: read the page back now and once more after the base window's auto apply (1 ms) ran
local function afterChange(key)
  refreshPage(key)
  if refreshEvent then removeEvent(refreshEvent) end
  refreshEvent = scheduleEvent(function()
    refreshEvent = nil
    if current == key then refreshPage(key) end
  end, 60)
end

local function bind(list, kind, src, mirror, label, labelBase)
  list[#list + 1] = { kind = kind, base = src, mirror = mirror, label = label, labelBase = labelBase }
end

local function makeRow(key, r, parent, list)
  local tip = r.tip
  if r.kind == 'field' then
    local c = r.control
    local src = c.widget
    local style = c.kind == 'select' and 'SetComboRow' or c.kind == 'range' and 'SetSliderRow' or 'SetEditRow'
    local row = g_ui.createWidget(style, parent)
    row.label:setText(translateLabel(r.label and r.label.text or ''))
    local ctl = row.control
    if c.kind == 'select' then
      for _, text in ipairs(c.options or {}) do ctl:addOption(tr(text)) end
      if src.currentIndex then ctl:setCurrentIndex(src.currentIndex, true) end
      ctl.onOptionChange = function(w)
        if syncing then return end
        local idx = M.comboIndex(w.currentIndex, src.currentIndex, #(src.options or {}))
        if idx and src:isEnabled() then src:setCurrentIndex(idx) end
        afterChange(key)
      end
    elseif c.kind == 'range' then
      ctl:setMinimum(c.min or 0)
      ctl:setMaximum(c.max or 100)
      local okStep, step = pcall(function() return src:getStep() end)
      if okStep and tonumber(step) and step > 0 then ctl:setStep(step) end
      ctl:setValue(src:getValue())
      ctl.onValueChange = function(_, value)
        if syncing then return end
        local v = M.sliderValue(value, src:getValue(), c.min, c.max)
        if v and src:isEnabled() then src:setValue(v) end
        afterChange(key)
      end
    else
      ctl:setText(textOf(src))
      ctl.onTextChange = function(_, text)
        if syncing then return end
        if src:isEnabled() and text ~= textOf(src) then src:setText(text) end
        afterChange(key)
      end
    end
    if tip then ctl:setTooltip(tip) row.label:setTooltip(tip) end
    bind(list, c.kind, src, ctl, row.label, r.label and r.label.widget or nil)
    if M.hasPreview(c) then
      local preview = g_ui.createWidget('SetNumberPreview', parent)
      list[#list + 1] = { kind = 'preview', base = src, mirror = preview, hint = g_ui.createWidget('SetPara', parent) }
    end
  elseif r.kind == 'check' then
    local src = r.item.widget
    local box = g_ui.createWidget('SetCheck', parent)
    box:setText(translateLabel(r.item.text or ''))
    box:setChecked(src:isChecked())
    box.onCheckChange = function(_, checked)
      if syncing then return end
      if src:isEnabled() and src:isChecked() ~= checked then
        -- a click as on the base box: its own onClick (a radio group, a custom handler) or the toggle
        if src.onClick then signalcall(src.onClick, src) else src:setChecked(checked) end
      end
      afterChange(key)
    end
    if tip then box:setTooltip(tip) end
    bind(list, 'check', src, box)
  elseif r.kind == 'button' then
    local src = r.item.widget
    local row = g_ui.createWidget('SetButtonRow', parent)
    row.button:setText(translateLabel(r.item.text or ''))
    row.button.onClick = function()
      if src:isEnabled() and src.onClick then signalcall(src.onClick, src) end
      afterChange(key)
    end
    if tip then row.button:setTooltip(tip) end
    bind(list, 'button', src, row.button)
  elseif r.kind == 'text' or r.kind == 'para' then
    local label = g_ui.createWidget(r.kind == 'text' and 'SetText' or 'SetPara', parent)
    label:setText(translateLabel(r.item.text or ''))
    if tip then label:setTooltip(tip) label:setPhantom(false) end
    list[#list + 1] = { kind = 'label', base = r.item.widget, mirror = label, label = label, labelBase = r.item.widget }
  elseif r.kind == 'sep' then
    g_ui.createWidget('SetSep', parent)
  end
end

local function classicRow(parent, sourceId)
  local row = g_ui.createWidget('SetClassicRow', parent)
  row.button.onClick = function() openClassic(sourceId) end
end

local function buildMirror(key)
  local page = pageWidget(key)
  local body = page and page:getChildById('body')
  if not body then return end
  body:destroyChildren()
  local list = {}
  bindings[key] = list
  local cs = base()
  for _, src in ipairs(M.SOURCES[key] or {}) do
    local head = g_ui.createWidget('SetSection', body)
    head:setText(tr(src.label))
    heads[src.id] = head
    local root = cs and cs.loadedWindows and cs.loadedWindows[src.id]
    local rows, unsupported = {}, true
    if root and ChaosRmlForm and ChaosRmlForm.collect then
      local ok, items = pcall(ChaosRmlForm.collect, root)
      if ok and type(items) == 'table' then rows, unsupported = M.plan(items) end
    end
    local parent = body
    for _, r in ipairs(rows) do
      if r.kind == 'group' then
        parent = g_ui.createWidget('SetCard', body)
      elseif r.kind == 'endgroup' then
        parent = body
      else
        local ok, err = pcall(makeRow, key, r, parent, list)
        if not ok then warn('row', err) end
      end
    end
    if unsupported or #rows == 0 then classicRow(body, src.id) end
  end
  refreshPage(key)
end

local function buildHotkeys()
  local page = pageWidget('hotkeys')
  local body = page and page:getChildById('body')
  if not body or body:getChildCount() > 0 then return end
  local head = g_ui.createWidget('SetSection', body)
  head:setText(tr('Hotkey pages'))
  head:setMarginTop(0)
  for _, h in ipairs(M.HOTKEYS) do
    local row = g_ui.createWidget('SetLinkRow', body)
    row.title:setText(tr(h.label))
    row.hint:setText(tr(h.hint))
    row.button.onClick = function() openClassic(h.id) end
  end
  local hk = modules and modules.game_hotkeys
  if hk and type(hk.toggle) == 'function' then
    local head2 = g_ui.createWidget('SetSection', body)
    head2:setText(tr('Hotkey window'))
    local row = g_ui.createWidget('SetLinkRow', body)
    row.title:setText(tr('Hotkeys'))
    row.hint:setText(tr('The hotkey window: a key for a spell, an item or a line of text.'))
    row.button:setText(tr('Open'))
    row.button.onClick = function()
      hideWindow()
      hk.toggle()
    end
  end
end

-- ---------------------------------------------------------------- Performance (ChaosPerf, client_chaos_perf)
local function perf() return rawget(_G, 'ChaosPerf') end

local function refreshPerf()
  local page = pageWidget('perf')
  if not page then return end
  local P = perf()
  local ok = P ~= nil
  for _, id in ipairs({ 'perfShow', 'perfProfile', 'perfRecord', 'perfCopy' }) do
    local w = page:getChildById(id)
    if w then w:setEnabled(ok) end
  end
  if not ok then
    page:getChildById('perfStatus'):setText(tr('The performance tools are not loaded.'))
    return
  end
  syncing = true
  if P.profileOn then page:getChildById('perfProfile'):setChecked(P.profileOn()) end
  syncing = false
  page:getChildById('perfRecord'):setEnabled(not (P.isRecording and P.isRecording()))
  page:getChildById('perfCopy'):setEnabled(P.lastReport and P.lastReport() ~= nil or false)
  page:getChildById('perfStatus'):setText(P.status and P.status() or '')
end

function perfShow()
  local P = perf()
  if P and P.show then P.show() end
end

function perfProfile(checked)
  if syncing then return end
  local P = perf()
  if P and P.setProfile then P.setProfile(checked) end
  refreshPerf()
end

function perfRecord()
  local P = perf()
  if P and P.record then P.record() end
  refreshPerf()
end

function perfCopy()
  local P = perf()
  if P and P.copy then P.copy() end
  refreshPerf()
end

-- ChaosPerf tells when a record starts, ends or the status changes
function onPerfChanged()
  if isSettingsOpen('perf') then refreshPerf() end
end

-- ---------------------------------------------------------------- the window
local function markRail(key)
  if not alive(window) then return end
  for k, id in pairs(RAIL) do
    local row = window:recursiveGetChildById(id)
    if row then row:setChecked(k == key) end
  end
end

local function showEmpty(key)
  local empty = window:recursiveGetChildById('emptyState')
  if not empty then return end
  local page = pageWidget(key)
  local missing = OWNED[key] ~= nil and (not page or page:getChildCount() == 0)
  empty:setVisible(missing)
  if missing then empty:getChildById('emptyHint'):setText(tr(OWNED[key])) end
end

-- ---------------------------------------------------------------- the search (O1260)
local function foldText(text)
  local help = modules and modules.game_helpsearch -- loads after this module
  local core = help and help.HelpCore
  if core and core.fold then return core.fold(text) end
  return tostring(text or ''):lower()
end

local function collected(root)
  if not root or not ChaosRmlForm or not ChaosRmlForm.collect then return {} end
  local ok, items = pcall(ChaosRmlForm.collect, root)
  if not ok or type(items) ~= 'table' then return {} end
  return (M.plan(items))
end

-- every option of every page, read from the base pages and the pages of the other modules as they are now
local function buildIndex()
  local out = {}
  local function add(e) out[#out + 1] = e end
  local cs = base()
  for _, r in ipairs(M.RAIL) do
    local page = tr(r.label)
    add({ key = r.key, name = page, path = tr(M.SUBTITLE[r.key] or ''), more = '' })
    for _, src in ipairs(M.SOURCES[r.key] or {}) do
      local place = { key = r.key, page = page, section = tr(src.label), source = src.id }
      if place.section ~= page then
        add({ key = r.key, source = src.id, name = place.section, path = page, more = '' })
      end
      local root = cs and cs.loadedWindows and cs.loadedWindows[src.id]
      for _, e in ipairs(S.entries(collected(root), place)) do add(e) end
    end
    if r.key == 'hotkeys' then
      for _, h in ipairs(M.HOTKEYS) do
        add({ key = r.key, name = tr(h.label), path = page, more = tr(h.hint) })
      end
    elseif not M.SOURCES[r.key] then
      for _, e in ipairs(S.entries(collected(pageWidget(r.key)), { key = r.key, page = page })) do add(e) end
    end
  end
  return out
end

local function clearFound()
  if foundEvent then removeEvent(foundEvent) foundEvent = nil end
  if alive(found) then found:destroy() end
  found = nil
end

-- brings the option of a result into view and frames it for a moment
local function showFound(e)
  clearFound()
  local target = not e.source and e.widget or nil
  for _, b in ipairs(e.source and e.widget and bindings[e.key] or {}) do
    if b.base == e.widget then target = b.mirror end
  end
  if e.source and not e.widget then target = heads[e.source] end
  if not alive(target) then return end
  -- the whole row, not only its control
  local id = target:getId()
  if e.source and e.widget and (id == 'control' or id == 'button') then target = target:getParent() end
  local area = target:getParent()
  while area and area:getClassName() ~= 'UIScrollArea' and area ~= window do area = area:getParent() end
  if area and area ~= window and area.ensureChildVisible then area:ensureChildVisible(target, { x = 0, y = 60 }) end
  if not e.widget then return end -- a section title needs no frame
  found = g_ui.createWidget('SetFound', target)
  foundEvent = scheduleEvent(function()
    foundEvent = nil
    clearFound()
  end, 2500)
end

local function openResult(e)
  setPage(e.key)
  -- the page was built just now: its rows have their places after the next layout
  if e.source or e.widget then scheduleEvent(function()
    if isSettingsOpen(e.key) and not searching then showFound(e) end
  end, 50) end
end

local function searchText()
  local edit = alive(window) and window:recursiveGetChildById('searchEdit')
  return edit and edit:getText() or ''
end

-- out of the results: the caller shows a page
function endSearch()
  searching, searchIndex = false, nil
  clearFound()
  local results = window:recursiveGetChildById('pageSearch')
  results:setVisible(false)
  results:getChildById('body'):destroyChildren()
  window:recursiveGetChildById('searchEmpty'):setVisible(false)
  if searchText() ~= '' then window:recursiveGetChildById('searchEdit'):setText('') end
end

local function drawResults()
  local hits, total = S.find(searchIndex, searchText(), foldText)
  local body = window:recursiveGetChildById('pageSearch'):getChildById('body')
  body:destroyChildren()
  for _, e in ipairs(hits) do
    local row = g_ui.createWidget('SetResult', body)
    row.name:setText(e.name)
    row.path:setText(e.path)
    row.onClick = function() openResult(e) end
  end
  window:recursiveGetChildById('searchEmpty'):setVisible(total == 0)
  window:recursiveGetChildById('pageSub'):setText(total > #hits and tr('The first %d of %d options.', #hits, total)
    or total == 1 and tr('1 option found.') or tr('%d options found.', total))
end

function onSearch()
  if not alive(window) or not window:isVisible() then return end
  if not S.active(searchText()) then
    -- back to the page, with what is typed kept
    if searching then
      local typed = searchText()
      setPage(current)
      if typed ~= '' then window:recursiveGetChildById('searchEdit'):setText(typed) end
    end
    return
  end
  if not searching then
    searching = true
    searchIndex = buildIndex()
    clearFound()
    runHook(current, 'onHide')
    for _, id in pairs(PAGE) do window:recursiveGetChildById(id):setVisible(false) end
    window:recursiveGetChildById('emptyState'):setVisible(false)
    window:recursiveGetChildById('pageSearch'):setVisible(true)
    window:recursiveGetChildById('pageTitle'):setText(tr('Search'))
    markRail(nil)
  end
  drawResults()
end

-- Escape: out of the search first, then out of the window
function escape()
  if searchText() ~= '' then
    if searching then setPage(current) else endSearch() end
    return
  end
  closeSettings()
end

function setPage(key)
  if not alive(window) or not PAGE[key] then return end
  local old = current
  if old ~= key and window:isVisible() and not searching then runHook(old, 'onHide') end
  endSearch()
  current = key
  for k, id in pairs(PAGE) do
    local page = window:recursiveGetChildById(id)
    if page then page:setVisible(k == key) end
  end
  markRail(key)
  local label = key
  for _, r in ipairs(M.RAIL) do
    if r.key == key then label = r.label end
  end
  window:recursiveGetChildById('pageTitle'):setText(tr(label))
  window:recursiveGetChildById('pageSub'):setText(tr(M.SUBTITLE[key] or ''))
  if M.SOURCES[key] then buildMirror(key)
  elseif key == 'hotkeys' then buildHotkeys()
  elseif key == 'perf' then refreshPerf() end
  showEmpty(key)
  runHook(key, 'onShow')
end

function settingsPage(key)
  if not OWNED[key] then return nil end
  return pageWidget(key)
end

function registerPage(key, hooks)
  if PAGE[key] then pageHooks[key] = type(hooks) == 'table' and hooks or nil end
end

function unregisterPage(key, hooks)
  if hooks == nil or pageHooks[key] == hooks then pageHooks[key] = nil end
end

function isSettingsOpen(key)
  if not alive(window) or not window:isVisible() then return false end
  return key == nil or current == key
end

function openSettings(key)
  if not alive(window) then return end
  if not M.isKey(key) then key = current end
  local wasShown = window:isVisible()
  window:show()
  window:raise()
  window:focus()
  if not wasShown or key ~= current or searching then setPage(key) end
end

-- hides the window without applying (the classic window takes over)
function hideWindow()
  if not alive(window) or not window:isVisible() then return end
  window:hide()
  if not searching then runHook(current, 'onHide') end
  endSearch()
end

function closeSettings()
  if not alive(window) then return end
  local wasShown = window:isVisible()
  window:hide()
  if refreshEvent then removeEvent(refreshEvent) refreshEvent = nil end
  if wasShown and not searching then runHook(current, 'onHide') end
  endSearch()
  for key in pairs(bindings) do
    local page = pageWidget(key)
    local body = page and page:getChildById('body')
    if body then body:destroyChildren() end
  end
  bindings, heads = {}, {}
  -- applies what is still pending and saves, as the base window's close does
  local cs = base()
  if wasShown and cs and type(cs.closeOptions) == 'function' then
    local optionsWindow = rawget(cs, 'optionsWindow')
    if not (alive(optionsWindow) and optionsWindow:isVisible()) then
      local ok, err = pcall(cs.closeOptions)
      if not ok then warn('closeOptions', err) end
    end
  end
end

function rail(key)
  if key ~= current or searching then setPage(key) end
end

-- the hub menu's Options card (the module comes as the first argument: not a page key)
function toggle()
  if isSettingsOpen() then closeSettings() else openSettings(current) end
end

function openHotkeys()
  openSettings('hotkeys')
end

-- the base window on a page: a hotkey page, or the top entry of a page with a list
function openClassic(sourceId)
  local cs = base()
  if not cs then return end
  hideWindow()
  local open = original or cs.openOptions
  if type(open) ~= 'function' then return end
  if M.isHotkeyPage(sourceId) then
    open(cs, sourceId)
    return
  end
  open(cs, nil)
  local top = M.CLASSIC_TOP[sourceId]
  local optionsWindow = rawget(cs, 'optionsWindow')
  local menu = alive(optionsWindow) and optionsWindow:recursiveGetChildById('options')
  local button = top and menu and menu:getChildById(top)
  if button and type(cs.onClickOptionButton) == 'function' then pcall(cs.onClickOptionButton, button) end
end

-- ---------------------------------------------------------------- the hook on client_settings.openOptions
local function hook()
  local cs = base()
  if not cs or type(cs.openOptions) ~= 'function' then return false end
  if hooked and cs.openOptions == hooked then return true end
  original = cs.openOptions
  hooked = function(self, redirectId)
    if not alive(window) then return original(self, redirectId) end
    local key = M.pageFor(redirectId)
    if redirectId ~= nil and not key then return original(self, redirectId) end
    if redirectId == nil and isSettingsOpen() then return closeSettings() end
    openSettings(key)
  end
  cs.openOptions = hooked
  return true
end

function isHooked()
  local cs = base()
  return hooked ~= nil and cs ~= nil and cs.openOptions == hooked
end

local function tryHook()
  hookEvent = nil
  if hook() then return end
  hookTries = hookTries + 1
  if hookTries < 40 then hookEvent = scheduleEvent(tryHook, 250) end
end

local function attachPerf()
  local P = perf()
  if P and P.setListener then P.setListener(onPerfChanged) end
end

function init()
  local ok, ui = pcall(g_ui.displayUI, 'options')
  if not ok or not ui then
    warn('window not loaded', ui)
    return
  end
  window = ui
  if not g_app.isMobile() and rootWidget:getWidth() >= 1080 then
    window.chaosMoved = true
    window:breakAnchors()
    window:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    window:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
  end
  window:hide()
  local row = window:recursiveGetChildById('pageSub')
  if row then row:setText('') end
  hookTries = 0
  tryHook()
  attachPerf()
end

function terminate()
  if hookEvent then removeEvent(hookEvent) hookEvent = nil end
  if refreshEvent then removeEvent(refreshEvent) refreshEvent = nil end
  if foundEvent then removeEvent(foundEvent) foundEvent = nil end
  local cs = base()
  if cs and hooked and cs.openOptions == hooked then cs.openOptions = original end
  hooked, original = nil, nil
  local P = perf()
  if P and P.setListener then P.setListener(nil) end
  if alive(window) then window:destroy() end
  window = nil
  bindings, heads, pageHooks = {}, {}, {}
  searching, searchIndex, found = false, nil, nil
end
