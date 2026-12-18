-- Soul Album (O930): monster souls on pages of family x band (server soulalbum.lua). A window opened from an "Album" tab
-- added to the Bestiary window (game_bestiary is not edited: the tab is put into its tab row at runtime, as game_nemesis
-- does). The server talks on extended opcode 179 (JSON, joined by registerExtendedJSONOpcode):
--   client -> server  open | page {k} | buy {m} | recycle {cards}
--   server -> client  album {...} | page {...} | msg {text, ok}
-- Pure parts: soulalbumview.lua (soulalbumview_test.lua).

local OPCODE = 179

local window
local album, page
local current -- the key of the page shown
local enabled = false -- true once the server sends hello or album (soulalbum_config.lua enabled; off in beta S2)
local handlers = {}
local bestiaryTab

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then g_logger.warning('[soulalbum] ' .. what .. ': ' .. tostring(err)) end
  end
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

-- a view text {pattern, args...} through tr(); '%s' alone is a value (a monster's name), not a key
local function text(t)
  if type(t) ~= 'table' then return '' end
  if t[1] == '%s' then return SoulAlbumView.plain(t) end
  local args = {}
  for i = 2, #t do
    local v = t[i]
    args[#args + 1] = type(v) == 'string' and tr(v) or v
  end
  return tr(t[1], (table.unpack or unpack)(args))
end

local function withCards()
  return alive(window) and window.cardsBox:isChecked() or false
end

local function renderAlbum()
  if not alive(window) then return end
  local V = SoulAlbumView
  local list = window.pageList
  list:destroyChildren()
  for _, r in ipairs(V.pageRows(album)) do
    local row = g_ui.createWidget('SoulAlbumPageRow', list)
    row.name:setText(tr(r.family) .. ' - ' .. tr(r.band))
    row.progress:setText(text(r.progress))
    row.progress:setColor(r.color)
    if r.key == current then row:setChecked(true) end
    row.onClick = function()
      current = r.key
      send('page', { k = r.key })
    end
  end
  window.dustLabel:setText(text(V.dustLine(album)))
  window.recycleButton:setText(text(V.recycleLine(album, withCards())))
  window.recycleButton:setEnabled(V.recycleGain(album, withCards()) > 0)
  window.titleLabel:setText(text(V.titleLine(album)))
  window.titleLabel:setColor(V.COLOR_PART)
  local lines = {}
  for _, b in ipairs(V.bonusLines(album)) do lines[#lines + 1] = text(b) end
  window.bonusLabel:setText(#lines > 0 and table.concat(lines, '   ') or text(V.filledLine(album)))
  window.filledLabel:setText(text(V.filledLine(album)))
end

local function renderPage()
  if not alive(window) then return end
  local V = SoulAlbumView
  local list = window.slotList
  list:destroyChildren()
  window.emptyHint:setVisible(page == nil)
  window.pageTitle:setText(page and text(V.pageTitle(page)) or tr('Soul Album'))
  for _, s in ipairs(V.slotRows(page)) do
    local row = g_ui.createWidget('SoulAlbumSlotRow', list)
    row.name:setText(text(s.name))
    row.souls:setText(text(s.souls))
    if s.held then row.souls:setColor(V.COLOR_FULL) end
    if s.look > 0 then
      pcall(function() row.creature:setOutfit({ type = s.look }) end)
    end
    row.buy:setText(text(s.buy))
    row.buy:setEnabled(s.canBuy)
    row.buy:setVisible(not s.held)
    if s.tip then row.buy:setTooltip(text(s.tip)) end
    row.buy.onClick = function() send('buy', { m = s.key }) end
  end
end

function show()
  if not enabled or not alive(window) then return end
  window:show()
  window:raise()
  window:focus()
  send('open')
end

function hide()
  if alive(window) then window:hide() end
end

function toggle()
  if not alive(window) then return end
  if window:isVisible() then hide() else show() end
end

function recycle()
  send('recycle', { cards = withCards() })
end

-- ---------------------------------------------------------------- the Bestiary window's tab
local function addBestiaryTab()
  if alive(bestiaryTab) then return end
  local root = g_ui.getRootWidget()
  local bw = root and root:getChildById('bestiaryWindow')
  local tabs = bw and bw:getChildById('tabs')
  if not tabs then return end
  bestiaryTab = g_ui.createWidget('BestiaryTab', tabs)
  bestiaryTab:setId('soulAlbumTab')
  bestiaryTab:setText(tr('Album'))
  bestiaryTab:setTooltip(tr('Soul Album: the souls of the monsters you hunt'))
  bestiaryTab.onClick = function() show() end
  tabs:setWidth(tabs:getWidth() + bestiaryTab:getWidth() + bestiaryTab:getMarginRight())
end

local function removeBestiaryTab()
  if not alive(bestiaryTab) then
    bestiaryTab = nil
    return
  end
  local tabs = bestiaryTab:getParent()
  local w = bestiaryTab:getWidth() + bestiaryTab:getMarginRight()
  bestiaryTab:destroy()
  bestiaryTab = nil
  if tabs then pcall(function() tabs:setWidth(tabs:getWidth() - w) end) end
end

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  if msg.action == 'hello' then
    enabled = true
    addBestiaryTab()
    return
  end
  local data = type(msg.data) == 'table' and msg.data or nil
  if msg.action == 'album' then
    enabled = true
    addBestiaryTab()
    album = data
    renderAlbum()
  elseif msg.action == 'page' then
    page = data
    current = data and type(data.k) == 'string' and data.k or current
    renderPage()
    renderAlbum()
  elseif msg.action == 'msg' and data and type(data.text) == 'string' and alive(window) then
    -- the server's answer (already in the player's language) on the caption line until the next album
    window.titleLabel:setText(data.text:sub(1, 160))
    window.titleLabel:setColor(data.ok and SoulAlbumView.COLOR_FULL or SoulAlbumView.COLOR_ERROR)
  end
end

-- ---------------------------------------------------------------- lifecycle
local function onGameStart()
  album, page, current = nil, nil, nil
  if enabled then addBestiaryTab() end
end

local function onGameEnd()
  enabled = false
  hide()
  removeBestiaryTab()
  album, page, current = nil, nil, nil
end

function init()
  local ok, ui = pcall(g_ui.displayUI, 'soulalbum')
  if ok and ui then
    window = ui
    window:hide()
    window.cardsBox.onCheckChange = function() renderAlbum() end
  else
    g_logger.warning('[soulalbum] window not loaded: ' .. tostring(ui))
  end
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  enabled = false
  removeBestiaryTab()
  if alive(window) then window:destroy() end
  window, album, page, current, bestiaryTab = nil, nil, nil, nil, nil
  handlers = {}
end
