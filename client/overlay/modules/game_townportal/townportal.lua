-- Town Portal (server: server/data/scripts/chaos/townportal.lua, extended opcode 239, JSON {action, data}).
--   client -> server  open | get | select {id} | cast
--   server -> client  state {open, selected, cooldown, cooldownTotal, styles = [{id, name, desc, route, how, owned,
--                     selected, clientItem}]}     cast {ms}     castEnd {result}
-- The menu (Character -> Town Portal / Portal Style) calls cast and toggle; the action bar uses the spell
-- "Town Portal" (game_chaosspells) and lands in the same server code. While the portal opens a cast bar fills
-- over the character (game_castbar, the bar of the cast-time spells; a dependency of this module). Portal Style is the
-- page of that name in the Wardrobe (game_outfitextras hosts it since UI revamp batch 12).

local OPCODE = 239

local window -- the Portal Style page (PortalPage) inside the Wardrobe
local hooks
local state
local selectedId
local rowWidgets = {}
local refreshEvent

-- the Wardrobe of game_outfitextras hosts the page
local function host() return modules.game_outfitextras end
local function isOpen()
  local h = host()
  return window ~= nil and h ~= nil and h.isWardrobeOpen ~= nil and h.isWardrobeOpen('portal') or false
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function styleOf(id)
  for _, s in ipairs(state and state.styles or {}) do
    if s.id == id then return s end
  end
  return nil
end

local function routeText(s)
  if s.route == 'store' then return s.owned and tr('Store - owned') or (tr('Store') .. (s.price and (' - ' .. s.price .. ' coins') or ''))
  elseif s.route == 'achievement' then return s.owned and tr('Achievement - unlocked') or tr('Achievement - locked')
  elseif s.route == 'season' then return s.owned and tr('Season pass - unlocked') or tr('Season pass - locked')
  end
  return tr('Every character')
end

-- ---------------------------------------------------------------- page
local function showDetail()
  if not window then return end
  local d = window.detail
  local s = styleOf(selectedId)
  d:setVisible(s ~= nil)
  if not s then return end
  if s.clientItem then d.item:setItemId(s.clientItem) end
  d.nameLabel:setText(s.name .. (s.selected and ('  (' .. tr('in use') .. ')') or ''))
  d.descLabel:setText(s.desc or '')
  d.howLabel:setText(s.how or '')
  local store = s.route == 'store' and not s.owned
  d.selectButton:setEnabled(s.owned and not s.selected)
  d.selectButton:setVisible(not store) -- the Store takes its place on a locked store style
  d.storeButton:setVisible(store)
end

local function pick(id)
  selectedId = id
  for k, w in pairs(rowWidgets) do
    if k == id then w:focus() end
  end
  showDetail()
end

local function statusText()
  local left = state and tonumber(state.cooldown) or 0
  if left > 0 then
    return tr('Town Portal ready in %d s.', left)
  end
  return tr('Town Portal ready.')
end

local function showList()
  if not window or not state then return end
  window.styleList:destroyChildren()
  rowWidgets = {}
  for _, s in ipairs(state.styles or {}) do
    local row = g_ui.createWidget('PortalStyleRow', window.styleList)
    if s.clientItem then row.item:setItemId(s.clientItem) end
    -- the style in use says so in words, as the detail heading does (a bare '*' read as a stray mark, UI tour 2026-12-10)
    row.name:setText(s.name .. (s.selected and ('  (' .. tr('in use') .. ')') or ''))
    row.sub:setText(routeText(s))
    if not s.owned then
      row.name:setColor('#9b8c77') -- text.muted
      row.item:setOpacity(0.45)
    end
    local id = s.id
    row.onClick = function() pick(id) end
    rowWidgets[id] = row
  end
  window.statusLabel:setText(statusText())
  window.castButton:setEnabled((tonumber(state.cooldown) or 0) <= 0)
  pick(styleOf(selectedId) and selectedId or state.selected)
end

local function scheduleRefresh()
  if refreshEvent then removeEvent(refreshEvent) end
  refreshEvent = scheduleEvent(function()
    refreshEvent = nil
    if isOpen() then
      if state and (tonumber(state.cooldown) or 0) > 0 then
        state.cooldown = state.cooldown - 1
        window.statusLabel:setText(statusText())
        window.castButton:setEnabled(state.cooldown <= 0)
      end
      scheduleRefresh()
    end
  end, 1000)
end

function show()
  if not window then return end
  local h = host()
  if h and h.openWardrobe then h.openWardrobe('portal') end
  scheduleRefresh()
end

-- closes the Wardrobe when it shows this page
function hide()
  local h = host()
  if isOpen() and h.closeWardrobe then h.closeWardrobe() end
end

function toggle()
  if not window then return end
  if isOpen() then
    hide()
  else
    send('open')
  end
end

function selectCurrent()
  if selectedId then send('select', { id = selectedId }) end
end

function openStore()
  local shop = modules.game_shop
  if shop and type(shop.toggle) == 'function' then shop.toggle() end
end

-- the menu entry and the window button; the action bar uses the spell
function cast()
  if g_game.isOnline() then send('cast') end
end

-- ---------------------------------------------------------------- protocol
local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    -- the styles: tables with a name; anything else is left out (game_chaosguard/opcode_fuzz_test.lua)
    local styles = {}
    for _, s in ipairs(type(data.styles) == 'table' and data.styles or {}) do
      if type(s) == 'table' and s.id ~= nil then
        s.name = tostring(s.name or '?')
        styles[#styles + 1] = s
      end
    end
    data.styles = styles
    state = data
    showList()
    if data.open then show() end
  elseif msg.action == 'cast' then
    -- one cast bar for everything: game_castbar (a dependency) draws it over the character
    local cb = modules.game_castbar
    if cb and cb.startLocal then cb.startLocal(tr('Town Portal'), tonumber(data.ms) or 3000, 'portal') end
  elseif msg.action == 'castEnd' then
    local cb = modules.game_castbar
    if cb and cb.endLocal then cb.endLocal(tostring(data.result or 'done'), nil, 'portal') end
  end
end

local function onGameEnd()
  hide()
  state, selectedId, rowWidgets = nil, nil, {}
end

-- effects drawn under the creatures (base patch 0055, g_map.setGroundEffect): the Town Portal's channel circle
-- (server data/lib/chaos_pack27_fx_ids.lua portal_pad, sent once a second on the caster) lies on the floor; drawn
-- above the creatures it covered the character (live test winpkg-35). A client without the patch skips this.
GROUND_EFFECTS = { 744 }

local function setGroundEffects(on)
  if not g_map or type(g_map.setGroundEffect) ~= 'function' then return false end
  for _, id in ipairs(GROUND_EFFECTS) do
    pcall(g_map.setGroundEffect, id, on)
  end
  return true
end

function init()
  setGroundEffects(true)
  -- the page: built into the Portal Style tab of the Wardrobe (game_outfitextras attaches the ? button of the tab)
  pcall(g_ui.importStyle, 'townportal')
  local h = host()
  local slot = h and h.wardrobePage and h.wardrobePage('portal')
  local ok, ui = false, 'no Wardrobe page'
  if slot then ok, ui = pcall(g_ui.createWidget, 'PortalPage', slot) end
  if ok and ui then
    window = ui
    hooks = {
      onShow = function(viaTab)
        if viaTab and g_game.isOnline() then send('open') end
        scheduleRefresh()
      end,
    }
    h.registerPage('portal', hooks)
  else
    g_logger.warning('[townportal] page not loaded: ' .. tostring(ui))
  end
  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  setGroundEffects(false)
  disconnect(g_game, { onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  if refreshEvent then removeEvent(refreshEvent) end
  refreshEvent = nil
  local h = host()
  if hooks and h and h.unregisterPage then pcall(h.unregisterPage, 'portal', hooks) end
  hooks = nil
  if window then window:destroy() end
  window = nil
end
