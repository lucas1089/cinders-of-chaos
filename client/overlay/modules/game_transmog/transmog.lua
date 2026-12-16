-- Transmog (server data/scripts/chaos/transmog.lua, extended opcode 212, JSON {action, data}; long answers in parts
-- joined by ProtocolGame.registerExtendedJSONOpcode).
--   client -> server  open | looks {kind} | apply {slot, look} | remove {slot} | close
--   server -> client  state {open, money, fee, slots, kinds, total, sets}   looks {kind, rows}   result {ok, text}
-- The look itself reaches every item drawing through the item's custom attribute 8 (client base patch 0030); this
-- page only picks it. Previews use item:setAppearanceId on the page's own items. Menu: Character > Transmog (the
-- Transmog tab of the Wardrobe, game_outfitextras hosts the page since UI revamp batch 12), or right-click an equipped
-- item > Transmog.
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

local OPCODE = 212
local V = TransmogView

local window -- the Transmog page (TransmogPage) inside the Wardrobe
local hooks
local state
local selectedSlot
local selectedLook -- a wardrobe row {id, cid, name, set}
local looksByKind = {}
local requested = {}
local page = 'wardrobe'
local slotWidgets = {}
local reported = {}

-- the Wardrobe of game_outfitextras hosts the page
local function host() return modules.game_outfitextras end
local function isOpen()
  local h = host()
  return window ~= nil and h ~= nil and h.isWardrobeOpen ~= nil and h.isWardrobeOpen('transmog') or false
end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[transmog] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

-- a window item: its own client id, drawn with a look (client id) when given
local function showItem(widget, cid, lookCid)
  widget:setItemId(tonumber(cid) or 0)
  local item = widget:getItem()
  if item and lookCid and lookCid > 0 then
    pcall(function() item:setAppearanceId(lookCid) end)
  end
end

local function setStatus(text, ok)
  if not window then return end
  window.statusLabel:setText(text or '')
  window.statusLabel:setColor(ok == false and '#f07a66' or (ok and '#5fb35a' or '#b5a68e')) -- danger.text / success / text.secondary
end

local function selectedRow()
  return state and V.slotRow(state.slots, selectedSlot) or nil
end

-- ---------------------------------------------------------------- detail (middle)
local function refreshDetail()
  if not window then return end
  local d = window.detail
  local row = selectedRow()
  local item = row and row.item
  if item then
    showItem(d.ownItem, item.cid)
    local lookCid = selectedLook and selectedLook.cid or (item.look and item.look.cid) or nil
    showItem(d.previewItem, item.cid, lookCid)
    d.itemName:setText(item.name or '')
    local lookText = selectedLook and ('Preview: ' .. selectedLook.name)
      or (item.look and (tr('Looks like: %s', item.look.name)) or tr('Shows its own look'))
    d.lookName:setText(lookText)
    d.kindLabel:setText(item.kind and (item.kindName or item.kind) or '')
  else
    showItem(d.ownItem, 0)
    showItem(d.previewItem, 0)
    d.itemName:setText(row and row.name or '')
    d.lookName:setText('')
    d.kindLabel:setText('')
  end
  local info = V.detail(row, selectedLook, state and state.money)
  d.feeLabel:setText(info.fee)
  d.hintLabel:setText(info.hint)
  d.applyButton:setEnabled(info.apply)
  d.removeButton:setEnabled(info.remove)
end

-- ---------------------------------------------------------------- wardrobe (right)
-- the kit empty state over the look grid (audit 22): one line and a hint; nil title hides it. Without the theme helper
-- the old centred label carries both lines.
local function setEmpty(p, title, hint)
  local ES = rawget(_G, 'ChaosEmptyState')
  if ES then
    p.emptyLabel:hide()
    if title then ES.show(p, { title = title, hint = hint, over = 'lookList', width = 240 }) else ES.hide(p) end
    return
  end
  p.emptyLabel:setText(title and (hint and (title .. ' ' .. hint) or title) or '')
  p.emptyLabel:setVisible(title ~= nil)
end

local function refreshLooks()
  if not window then return end
  local p = window.wardrobePanel
  p.lookList:destroyChildren()
  local row = selectedRow()
  local kind = row and row.item and row.item.kind
  local kindInfo
  for _, k in ipairs(state and state.kinds or {}) do
    if k.key == kind then kindInfo = k end
  end
  if not kind then
    p.kindTitle:setText(tr('Looks'))
    setEmpty(p, tr('No piece picked.'), tr('Select an equipped helmet, armor, legs, boots, weapon or shield.'))
    return
  end
  p.kindTitle:setText(string.format('%s  %s', kindInfo and kindInfo.name or kind,
    kindInfo and V.progressText(kindInfo.unlocked, kindInfo.total) or ''))
  local rows = looksByKind[kind]
  if not rows then
    setEmpty(p, tr('Loading...'))
    if not requested[kind] then
      requested[kind] = true
      send('looks', { kind = kind })
    end
    return
  end
  rows = V.filter(rows, p.searchEdit:getText())
  if #rows > 0 then
    setEmpty(p, nil)
  elseif #looksByKind[kind] == 0 then
    setEmpty(p, tr('No look of this kind yet.'), tr('Carry or equip an item once to add its look to your wardrobe.'))
  else
    setEmpty(p, tr('Nothing matches the search.'))
  end
  for _, r in ipairs(rows) do
    local w = g_ui.createWidget('TransmogLook', p.lookList)
    w:setItemId(tonumber(r.cid) or 0)
    w:setTooltip(r.name .. (r.set and (tr('\n%s set', r.set)) or ''))
    w.look = r
    w.onClick = function()
      selectedLook = r
      refreshDetail()
    end
    if selectedLook and selectedLook.id == r.id then p.lookList:focusChild(w) end
  end
end

-- ---------------------------------------------------------------- collection page
local function refreshCollection()
  if not window or not state then return end
  local list = window.collectionPanel.collectionList
  list:destroyChildren()
  local head = g_ui.createWidget('ChaosKitHeading', list)
  head:setText(tr('Appearances by kind'))
  head:setTextAlign(AlignLeft)
  head:setHeight(22)
  for _, k in ipairs(state.kinds or {}) do
    local w = g_ui.createWidget('TransmogKindRow', list)
    w.name:setText(k.name)
    w.bar:setPercent(V.percent(k.unlocked, k.total))
    w.bar:setText(V.progressText(k.unlocked, k.total))
  end
  local head2 = g_ui.createWidget('ChaosKitHeading', list)
  head2:setText(tr('Appearance sets'))
  head2:setTextAlign(AlignLeft)
  head2:setHeight(26)
  for _, s in ipairs(V.sortSets(state.sets)) do
    local w = g_ui.createWidget('TransmogSetRow', list)
    w.name:setText(s.name)
    w.how:setText(V.setLine(s))
    w.how:setColor(s.owned and '#5fb35a' or (V.SOURCE_COLORS[s.source] or '#b5a68e'))
    w:setTooltip(s.desc or '')
    for _, l in ipairs(s.looks or {}) do
      local it = g_ui.createWidget('TransmogSetLook', w.looks)
      it:setItemId(tonumber(l.cid) or 0)
      it:setTooltip(l.name or '')
      if not s.owned then it:setOpacity(0.45) end
    end
  end
end

-- ---------------------------------------------------------------- equipment (left)
-- a label's text cut with "..." to its width (client_chaos_theme ChaosTheme.fitText), plain setText without the theme
local function fit(label, text)
  local theme = rawget(_G, 'ChaosTheme')
  if theme and theme.fitText then theme.fitText(label, text) else label:setText(text) end
end

local function refreshSlots()
  if not window or not state then return end
  local frame = window.gearFrame
  frame:destroyChildren()
  slotWidgets = {}
  for _, s in ipairs(state.slots or {}) do
    local w = g_ui.createWidget('TransmogSlotRow', frame)
    local item = s.item
    if item then
      showItem(w.item, item.cid, item.look and item.look.cid)
      fit(w.name, item.name)
    else
      showItem(w.item, 0)
      w.name:setText(s.name)
      w.name:setColor('#9b8c77') -- text.muted
    end
    fit(w.sub, V.slotSub(s))
    -- the row's tooltip has both lines whole: the rail is narrow and a long name or kind is cut with "..."
    w:setTooltip((item and item.name or s.name or '') .. '\n' .. V.slotSub(s))
    w.slot = s.slot
    w.onFocusChange = function(self, focused)
      if focused and selectedSlot ~= self.slot then
        selectedSlot = self.slot
        selectedLook = nil
        refreshDetail()
        refreshLooks()
      end
    end
    slotWidgets[s.slot] = w
  end
  local pick = V.pickSlot(state.slots, selectedSlot)
  selectedSlot = pick
  if pick and slotWidgets[pick] then frame:focusChild(slotWidgets[pick]) end
end

local function refreshAll()
  if not window or not state then return end
  refreshSlots()
  refreshDetail()
  refreshLooks()
  refreshCollection()
  local t = state.total or {}
  window.progressBar:setPercent(V.percent(t.unlocked, t.total))
  window.progressBar:setText(V.progressText(t.unlocked, t.total))
  window.goldLabel:setText(tr('Gold') .. ': ' .. V.gold(state.money))
end

function showPage(name)
  if not window then return end
  page = name == 'collection' and 'collection' or 'wardrobe'
  window.wardrobePanel:setVisible(page == 'wardrobe')
  window.collectionPanel:setVisible(page == 'collection')
  window.wardrobeTab:setChecked(page == 'wardrobe')
  window.collectionTab:setChecked(page == 'collection')
end

-- ---------------------------------------------------------------- actions
function applySelected()
  local row = selectedRow()
  if not row or not row.item or not selectedLook then return end
  send('apply', { slot = row.slot, look = selectedLook.id })
end

function removeSelected()
  local row = selectedRow()
  if not row or not row.item then return end
  send('remove', { slot = row.slot })
end

function show()
  send('open')
end

-- closes the Wardrobe when it shows this page
function hide()
  local h = host()
  if isOpen() and h.closeWardrobe then h.closeWardrobe() end
  selectedLook = nil
end

function toggle()
  if isOpen() then hide() else show() end
end

-- for other modules and tests
function getState()
  return { state = state, slot = selectedSlot, look = selectedLook, page = page,
    visible = isOpen() }
end

-- ---------------------------------------------------------------- protocol
local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    state = data
    -- the wardrobe may have grown (open scans the equipment, sets sync): ask again for the kinds when shown
    looksByKind, requested = {}, {}
    if selectedLook then
      -- keep the preview only while the slot still holds an item of that kind
      local row = selectedRow()
      if not row or not row.item then selectedLook = nil end
    end
    refreshAll()
    if data.open and window then
      showPage(page)
      local h = host()
      if h and h.openWardrobe then h.openWardrobe('transmog') end
    end
  elseif msg.action == 'looks' then
    if type(data.kind) == 'string' then
      looksByKind[data.kind] = type(data.rows) == 'table' and data.rows or {}
      refreshLooks()
    end
  elseif msg.action == 'result' then
    setStatus(data.text, data.ok)
    if data.ok then selectedLook = nil end
  end
end

-- right-click an equipped item: Transmog
local function hookMenu()
  local gi = modules.game_interface
  if not gi or not gi.addMenuHook then return end
  gi.addMenuHook('chaosTransmog', tr('Transmog'), safe('menu', function() show() end),
    safe('menuCondition', function(_, lookThing, useThing)
      local thing = useThing or lookThing
      if not thing or not thing.isItem or not thing:isItem() then return false end
      local pos = thing:getPosition()
      return pos and pos.x == 65535 and pos.y >= 1 and pos.y <= 10 and pos.y ~= 2 and pos.y ~= 3 and pos.y ~= 9 and pos.y ~= 10
    end))
end

local function onGameStart()
  state = nil
  looksByKind, requested = {}, {}
  hookMenu()
end

local function onGameEnd()
  hide()
  state = nil
end

function init()
  -- the page: built into the Transmog tab of the Wardrobe (game_outfitextras attaches the ? button of the tab)
  pcall(g_ui.importStyle, 'transmog')
  local h = host()
  local slot = h and h.wardrobePage and h.wardrobePage('transmog')
  local ok, ui = false, 'no Wardrobe page'
  if slot then ok, ui = pcall(g_ui.createWidget, 'TransmogPage', slot) end
  if ok and ui then
    window = ui
    window.wardrobePanel.searchEdit.onTextChange = safe('search', function() refreshLooks() end)
    showPage('wardrobe')
    hooks = {
      onShow = function(viaTab) if viaTab then send('open') end end,
      onHide = function() selectedLook = nil end,
    }
    h.registerPage('transmog', hooks)
  else
    g_logger.warning('[transmog] page not loaded: ' .. tostring(ui))
  end
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  local gi = modules.game_interface
  if gi and gi.removeMenuHook then pcall(gi.removeMenuHook, 'chaosTransmog') end
  local h = host()
  if hooks and h and h.unregisterPage then pcall(h.unregisterPage, 'transmog', hooks) end
  hooks = nil
  if window then window:destroy() window = nil end
  slotWidgets = {}
end
