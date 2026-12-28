-- Loot filter (Hunt -> Loot Filter), corpse highlights and the loot feed (monster and item icons over the Loot tab, or in
-- a small window of its own: setFeedDetached, O1217).
-- Server: server/data/scripts/chaos/lootfilter.lua, extended opcode 238 (JSON {action, data}).
--   server -> client  settings {s, unlocked, presets, samples, open}   (O869: s.routes = one action per drop row; free)
--                     code {code}   the shareable filter code of the settings (answer to export)
--                     peek {cid, corpse, items = [{i, id, c, r, u, o, g}]}      rarity data of an open container
--                     kill {k, m, look, p, items = [{n, id, c, r, u, o, g, nm, left}], drops = [{text, color, rank}]}
--                       one loot feed row: the monster's icon (look, a UICreature) and the item icons, no text
--                     update {k, left = [...]}   decay {k}   msg {text}
--                     beam {k, p, i}   handed to game_lootbeams (the light pillar over a corpse)
--                     settings also carry snd (sound per rule, vol, mute, hunt) and counts {session, total};
--                     kill carries hits {rule = items} and counts when a rule matched; counts {session, total}
--   client -> server  open | sync | set {s} | preset {name} | peek {cid} | take {k, n, id, one}
--                     export | import {code}   (O869: the shareable loot filter code)
--                     sound {s = snd} | reset {scope = session | total | all, rule}
-- Rule counters and sounds: the server counts the drops of your kills per filter rule (lootfilter_core.lua F.RULES);
-- this module shows them (filter window, optionally the Hunt Tracker's Chaos Drops tab) and plays the rule's sound
-- (sounds/*.ogg, made by client/tools/gen_lootfilter_sounds.py) on the Effect sound channel.
-- The rules used for drawing are in lootfilterlogic.lua (a mirror of the server's lootfilter_core.lua).

local OPCODE = 238
local L = LootFilterLogic

local MAX_ROWS = 50
local DIM_OPACITY = 0.45
local GONE_OPACITY = 0.6 -- with the dark veil and the check mark
local PEEK_DELAY = 60

local settings = L.defaults()
local snd = L.soundDefaults()
local counts = { session = L.counts(nil), total = L.counts(nil) }
local ruleRows = {}   -- [rule key] = row widget of the counters panel
local soundSaveEvent
local lastPlayed      -- {file, gain, rule, at}: the last alert played (for the in-game check)
local onCounts, playKillSound, tellGameSound -- defined with the counters panel below (used by the loot channel)
local presets = {}
local samples = {}

local window
local ui = {}         -- the widgets of the Loot window by id (they sit inside its pages: recursiveGetChildById)
local updatingUi = false
local saveEvent

local peekData = {}   -- [cid] = {corpse = bool, items = {[index] = row}}
local peekEvents = {}

local lootPanel       -- LootChannelPanel inside the console content panel
local rows = {}       -- [kill id] = {widget, icons = {[n] = {w, info}}}
local rowOrder = {}
local flashLabel, flashEvent
local feedWin         -- LootFeedWindow: holds lootPanel while the feed is out of the chat (O1217)
local feed = L.feedSettings(nil, nil)
local feedCharacter
local feedDrag        -- { kind = 'move' | 'resize', mx, my, x, y, width, height }

-- every handler the engine or another module calls runs through this: an error here is logged once per kind
-- and never reaches the caller (game_containers, the console, the protocol)
local reported = {}
local handlers = {} -- the wrapped callbacks connected in init()
-- a ChaosKit token (client_chaos_theme kit_tokens.lua), the hex when the theme is not loaded (UI revamp batch 4)
local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

local function safe(name, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok and not reported[name] then
      reported[name] = true
      g_logger.warning('[lootfilter] ' .. name .. ': ' .. tostring(err))
    end
  end
end

-- ---------------------------------------------------------------- protocol
local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function list(v)
  local out = {}
  if type(v) == 'table' then
    for _, x in ipairs(v) do out[#out + 1] = x end
  end
  return out
end

-- ---------------------------------------------------------------- item widget decoration
local imageOk = {}
local function setImage(widget, path)
  if imageOk[path] == nil then
    imageOk[path] = not g_resources or not g_resources.fileExists
      or g_resources.fileExists(path .. '.png') or g_resources.fileExists(path) or false
  end
  if imageOk[path] then widget:setImageSource(path) end
end

local function child(widget, id, style)
  local c = widget:getChildById(id)
  if not c then
    c = g_ui.createWidget('UIWidget', widget)
    c:setId(id)
    c:setPhantom(true)
    c:setFocusable(false)
    c:fill('parent')
    if style == 'glow' then
      setImage(c, '/modules/game_lootfilter/images/lf_glow')
    elseif style == 'soft' then
      setImage(c, '/modules/game_lootfilter/images/lf_glow_soft')
    elseif style == 'frame' then
      setImage(c, '/modules/game_lootfilter/images/lf_frame')
    elseif style == 'empty' then
      setImage(c, '/modules/game_lootfilter/images/lf_empty')
    elseif style == 'gone' then
      c:setBackgroundColor('#0c0a08c8') -- surface.inset, mostly opaque
      setImage(c, '/modules/game_lootfilter/images/lf_taken')
    end
  end
  return c
end

local function clearDecoration(widget)
  if not widget or widget:isDestroyed() then return end
  for _, id in ipairs({ 'lfGlow', 'lfGlowSoft', 'lfFrame', 'lfGone' }) do
    local c = widget:getChildById(id)
    if c then c:hide() end
  end
  if widget.lfDimmed then
    widget:setOpacity(1)
    widget.lfDimmed = nil
  end
end

-- state: 'highlight' | 'normal' | 'dim'; gone: looted (loot channel only)
local function decorate(widget, info, allowDim, gone)
  if not widget or widget:isDestroyed() then return end
  local state = L.classify(info, settings)
  local color = L.color(info)
  -- orbs: a thin faint ring instead of the wide glow, and no frame on top (L.glowStyle)
  local soft = L.glowStyle(info) == 'soft'
  local glow = child(widget, 'lfGlow', 'glow')
  local softGlow = child(widget, 'lfGlowSoft', 'soft')
  local frame = child(widget, 'lfFrame', 'frame')
  local lit = color and state == 'highlight' and not gone
  if lit and not soft then
    glow:setImageColor(color)
    glow:show()
  else
    glow:hide()
  end
  if lit and soft then
    softGlow:setImageColor(color)
    softGlow:show()
  else
    softGlow:hide()
  end
  -- one frame per slot: game_itemrarity draws one from the item's custom attributes (widget.irColor)
  if color and not gone and not widget.irColor and not (lit and soft) then
    frame:setImageColor(color)
    frame:show()
  else
    frame:hide()
  end
  local goneOverlay = widget:getChildById('lfGone')
  if gone then
    child(widget, 'lfGone', 'gone'):show()
    widget:setOpacity(GONE_OPACITY)
    widget.lfDimmed = true
  else
    if goneOverlay then goneOverlay:hide() end
    if allowDim and state == 'dim' then
      widget:setOpacity(DIM_OPACITY)
      widget.lfDimmed = true
    elseif widget.lfDimmed then
      widget:setOpacity(1)
      widget.lfDimmed = nil
    end
  end
end

-- ---------------------------------------------------------------- containers
local function decorateContainer(container)
  if not container or not container.itemsPanel or container.itemsPanel:isDestroyed() then return end
  local data = peekData[container:getId()]
  local first = container.getFirstIndex and container:getFirstIndex() or 0
  -- feature 126 (GameItemCustomAttributes): the items carry their own rarity, so a stale row is told apart (L.rowFits)
  local attrsOn = g_game.getFeature ~= nil and g_game.getFeature(126) == true
  for slot = 0, container:getCapacity() - 1 do
    local widget = container.itemsPanel:getChildById('item' .. slot)
    if widget then
      local item = container:getItem(slot)
      local row = data and data.items[first + slot]
      if L.rowFits(row, item, attrsOn) then
        decorate(widget, row, data.corpse, false)
      else
        clearDecoration(widget)
      end
    end
  end
end

local function requestPeek(container)
  local cid = container:getId()
  if peekEvents[cid] then removeEvent(peekEvents[cid]) end
  peekEvents[cid] = scheduleEvent(function()
    peekEvents[cid] = nil
    if g_game.isOnline() then send('peek', { cid = cid }) end
  end, PEEK_DELAY)
end

-- one redraw per container per frame (L.coalescer): a big Auto Seller sale or Loot Bag sort is one engine call per item
-- (onSizeChange and onRemoveItem each), and every call walked every slot of the window. The run looks the container up
-- by id, so a window opened in its place in between is the one drawn; stale rows are cleared then.
local decorateLater = L.coalescer(function(fn) addEvent(fn) end)
local function onContainerChange(container)
  local cid = container:getId()
  decorateLater(cid, safe('decorate', function()
    local c = g_game.getContainer(cid)
    if c then decorateContainer(c) end
  end))
  requestPeek(container)
end

local function onContainerOpen(container)
  peekData[container:getId()] = nil
  requestPeek(container)
end

local function onContainerClose(container)
  peekData[container:getId()] = nil
end

local function onPeek(data)
  local cid = tonumber(data.cid)
  if not cid then return end
  local items = {}
  for _, r in ipairs(list(data.items)) do
    if type(r) == 'table' then items[tonumber(r.i) or -1] = r end
  end
  peekData[cid] = { corpse = data.corpse and true or false, items = items }
  local container = g_game.getContainer(cid)
  if container then decorateContainer(container) end
end

local function redrawContainers()
  for _, container in pairs(g_game.getContainers()) do
    decorateContainer(container)
  end
end

-- ---------------------------------------------------------------- loot channel
local function getChat()
  local console = modules.game_console
  local chat = console and console.g_chat or nil
  if type(chat) ~= 'table' and type(chat) ~= 'userdata' then return nil end
  return chat
end

local function updatePanelVisibility()
  if not lootPanel or lootPanel:isDestroyed() then return end
  if feedWin and not feedWin:isDestroyed() and lootPanel:getParent() == feedWin.body then
    lootPanel:setVisible(true) -- out of the chat: whatever tab is selected there
    feedWin:setVisible(settings.icons == true and g_game.isOnline())
    return
  end
  local chat = getChat()
  local current = chat and chat.getCurrentTabName and chat:getCurrentTabName() or ''
  lootPanel:setVisible(settings.icons and current == 'Loot')
end

local function ensureLootTab()
  local chat = getChat()
  if not settings.icons or not chat then return end
  if chat.getTabByName and not chat:getTabByName('Loot') and modules.game_console.openLootChannel then
    modules.game_console.openLootChannel()
  end
end

local function ensureLootPanel()
  if lootPanel and not lootPanel:isDestroyed() then return lootPanel end
  local chat = getChat()
  if not chat or not chat.contentPanel then return nil end
  local ok, panel = pcall(g_ui.createWidget, 'LootChannelPanel', chat.contentPanel)
  if not ok or not panel then return nil end
  lootPanel = panel
  lootPanel:hide()
  lootPanel.detach.onClick = safe('detach', function() setFeedDetached(true) end)
  lootPanel.detach:setVisible(not g_app.isMobile())
  if chat.tabBar then
    connect(chat.tabBar, { onTabChange = handlers.tab or updatePanelVisibility })
  end
  updatePanelVisibility()
  return lootPanel
end

-- ---------------------------------------------------------------- the feed in its own window (O1217, owner 2026-12-28)
-- The same panel moves between the chat's Loot tab and LootFeedWindow, so its rows, clicks and tooltips stay as they
-- are. While it is out, the Loot tab of the chat shows its text lines. Place, size and state are kept per character.
local function saveFeed()
  if not feedCharacter then return end
  local ok, node = pcall(g_settings.getNode, L.FEED_NODE)
  pcall(g_settings.setNode, L.FEED_NODE, L.feedStore(ok and node or nil, feedCharacter, feed))
  pcall(g_settings.save)
end

local function placeFeed()
  if feedDrag or not feedWin or feedWin:isDestroyed() then return end
  local parent = feedWin:getParent()
  local r = L.feedRect(feed, parent:getWidth(), parent:getHeight())
  feedWin:setSize({ width = r.width, height = r.height })
  feedWin:setMarginLeft(r.x)
  feedWin:setMarginTop(r.y)
end

local function endFeedDrag(w)
  if not feedDrag then return false end
  feedDrag = nil
  if w then w:ungrabMouse() end
  saveFeed()
  return true
end

-- safe() for a mouse handler: the engine needs its answer (true: the press is taken)
local function answers(name, fn)
  return function(self, pos, button)
    local taken = false
    safe(name, function() taken = fn(self, pos, button) == true end)()
    return taken
  end
end

local function wireFeed(w, kind)
  w.onMousePress = answers('feedpress', function(self, pos, button)
    if button ~= MouseLeftButton then return false end
    local guard = rawget(_G, 'ChaosDragGuard')
    if guard and guard.onChild(self, pos) then return false end
    local parent = feedWin:getParent()
    local r = L.feedRect(feed, parent:getWidth(), parent:getHeight())
    feedDrag = { kind = kind, mx = pos.x, my = pos.y, x = r.x, y = r.y, width = r.width, height = r.height }
    self:grabMouse()
    return true
  end)
  w.onMouseMove = answers('feedmove', function(self, pos)
    local d = feedDrag
    if not d then return false end
    local guard = rawget(_G, 'ChaosDragGuard')
    if guard and guard.stale() then return endFeedDrag(self) end
    local dx, dy = pos.x - d.mx, pos.y - d.my
    local want = { x = d.x, y = d.y, width = d.width, height = d.height }
    if d.kind == 'move' then want.x, want.y = d.x + dx, d.y + dy
    else want.width, want.height = d.width + dx, d.height + dy end
    local parent = feedWin:getParent()
    local r = L.feedRect(want, parent:getWidth(), parent:getHeight())
    feed.x, feed.y, feed.width, feed.height = r.x, r.y, r.width, r.height
    feedWin:setSize({ width = r.width, height = r.height })
    feedWin:setMarginLeft(r.x)
    feedWin:setMarginTop(r.y)
    return true
  end)
  w.onMouseRelease = answers('feedrelease', function(self) return endFeedDrag(self) end)
end

local function ensureFeedWindow()
  if feedWin and not feedWin:isDestroyed() then return feedWin end
  local gi = modules.game_interface
  local root = gi and gi.getRootPanel and gi.getRootPanel()
  if not root then return nil end
  g_ui.importStyle('lootfeed')
  feedWin = g_ui.createWidget('LootFeedWindow', root)
  feedWin:setId('lootFeedWindow')
  feedWin:addAnchor(AnchorTop, 'parent', AnchorTop)
  feedWin:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  local header = feedWin.header
  wireFeed(header, 'move')
  wireFeed(feedWin.grip, 'resize')
  header.onDoubleClick = answers('feedplace', function(self)
    endFeedDrag(self)
    feed.x, feed.y, feed.width, feed.height = nil, nil, L.FEED_W, L.FEED_H
    placeFeed()
    saveFeed()
    return true
  end)
  header.dock.onClick = safe('dock', function() setFeedDetached(false) end)
  return feedWin
end

-- the panel into the window or back into the chat
local function applyFeed()
  local panel = lootPanel
  if not panel or panel:isDestroyed() then return end
  local chat = getChat()
  local out = feed.detached and not g_app.isMobile()
  local target
  if out then
    local win = ensureFeedWindow()
    target = win and win.body
  else
    target = chat and chat.contentPanel
  end
  if target and panel:getParent() ~= target then
    panel:breakAnchors()
    panel:setParent(target)
    panel:fill('parent')
  end
  panel.detach:setVisible(not out and not g_app.isMobile())
  panel.list:setMarginRight(out and 12 or 32) -- the column of the detach button, only in the chat
  if out then placeFeed()
  elseif feedWin and not feedWin:isDestroyed() then feedWin:hide() end
  updatePanelVisibility()
end

function isFeedDetached() return feed.detached == true end

-- puts the feed in its own window (true) or back in the chat (false); the icons of the feed are switched on with it
function setFeedDetached(on)
  if g_app.isMobile() or not ensureLootPanel() then return end
  feed.detached = on == true
  feedDrag = nil
  if feed.detached and not settings.icons then
    settings.icons = true
    if ui.icons then
      updatingUi = true
      ui.icons:setChecked(true)
      updatingUi = false
    end
    send('set', { s = settings })
  end
  applyFeed()
  if feed.detached and feedWin then feedWin:raise() end
  saveFeed()
end

function toggleFeed() setFeedDetached(not feed.detached) end

local function setIconState(icon)
  local info = icon.info
  local count, gone = L.iconCount(info)
  icon.w:setItemCount(count)
  decorate(icon.w, info, true, gone)
  icon.w:setTooltip(L.tooltip(info))
end

local function onIconClick(row, icon)
  local left = tonumber(icon.info.left) or 0
  if left <= 0 then return end
  send('take', { k = row.k, n = icon.info.n, id = icon.info.id, one = g_keyboard.isShiftPressed() })
end

local function dropRow(k)
  local row = rows[k]
  rows[k] = nil
  if row and row.widget and not row.widget:isDestroyed() then
    row.widget:destroy()
  end
end

local function showFlash(list)
  local drops = {} -- an entry that is no table is left out
  for _, x in ipairs(type(list) == 'table' and list or {}) do
    if type(x) == 'table' then drops[#drops + 1] = x end
  end
  if #drops == 0 then return end
  local gi = modules.game_interface
  local root = gi and ((gi.getMapPanel and gi.getMapPanel()) or (gi.getRootPanel and gi.getRootPanel()))
  if not root then return end
  if flashLabel and not flashLabel:isDestroyed() and flashLabel:getParent() ~= root then
    flashLabel:destroy()
    flashLabel = nil
  end
  if not flashLabel or flashLabel:isDestroyed() then
    flashLabel = g_ui.createWidget('UILabel', root)
    flashLabel:setFont('verdana-11px-rounded')
    flashLabel:setTextAutoResize(true)
    flashLabel:setPhantom(true)
    flashLabel:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    flashLabel:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    flashLabel:setMarginBottom(150) -- above the character (the map panel may reach above the screen)
    flashLabel:setId('lfFlash')
  end
  local d = drops[1] -- the best one: a unique, else the highest rarity
  for _, x in ipairs(drops) do
    if (tonumber(x.rank) or 0) > (tonumber(d.rank) or 0) then d = x end
  end
  flashLabel:setText(d.text or '')
  flashLabel:setColor(d.color or kit('white', '#ffffff'))
  flashLabel:show()
  flashLabel:raise()
  if flashEvent then removeEvent(flashEvent) end
  flashEvent = scheduleEvent(function()
    flashEvent = nil
    if flashLabel and not flashLabel:isDestroyed() then flashLabel:hide() end
  end, 4000)
end

local function onKill(data)
  local drops = list(data.drops)
  showFlash(drops)
  if type(data.counts) == 'table' then onCounts(data.counts) end
  local alerted = false
  if type(data.hits) == 'table' then alerted = playKillSound(data.hits) end
  tellGameSound(data, alerted)
  local panel = ensureLootPanel()
  if not panel then return end
  ensureLootTab()
  local r = L.feedRow(data, os.time())
  if not r then return end
  local k = r.k
  if rows[k] then -- the same id again (the server's counter restarted): the new row replaces the old one
    dropRow(k)
    for i = #rowOrder, 1, -1 do
      if rowOrder[i] == k then table.remove(rowOrder, i) end
    end
  end
  panel.hint:hide() -- the how-to line only while the tab is empty
  -- one row: the monster's icon, then the item icons (no text; names, counts and times are in the tooltips)
  local widget = g_ui.createWidget('LootChannelRow', panel.list)
  local mob = g_ui.createWidget('LootChannelMonster', widget)
  -- fit the look's own size into the cell, centred: a rat stays 1:1, a dragon is scaled down (not a fixed 64 px box)
  pcall(mob.setOldScaling, mob, true)
  pcall(mob.setCenter, mob, true)
  if r.outfit then
    local ok = pcall(mob.setOutfit, mob, r.outfit)
    if not ok then pcall(mob.setOutfit, mob, { type = r.outfit.type, auxType = r.outfit.auxType }) end
  end
  mob:setTooltip(r.tip)
  if r.empty then child(mob, 'lfEmpty', 'empty'):show() end -- a veil and a small empty mark, no text
  local row = { k = k, widget = widget, icons = {} }
  for _, info in ipairs(r.items) do
    local w = g_ui.createWidget('LootChannelItem', widget)
    w:setItemId(tonumber(info.id) or 0)
    w:setVirtual(true)
    local icon = { w = w, info = info }
    row.icons[info.n] = icon
    w.onMouseRelease = function(self, mousePos, button)
      if button == MouseLeftButton and self:containsPoint(mousePos) then
        onIconClick(row, icon)
        return true
      end
      return false
    end
    if modules.game_itemfinder and modules.game_itemfinder.attach then modules.game_itemfinder.attach(w, tonumber(info.id)) end -- right-click: Where to find
    setIconState(icon)
  end
  rows[k] = row
  rowOrder[#rowOrder + 1] = k
  for _, old in ipairs(L.trim(rowOrder, MAX_ROWS)) do
    dropRow(old)
  end
end

local function onUpdate(data)
  local row = rows[tonumber(data.k) or -1]
  if not row then return end
  for n, left in ipairs(list(data.left)) do
    local icon = row.icons[n]
    if icon then
      icon.info.left = tonumber(left) or 0
      setIconState(icon)
    end
  end
end

local function onDecay(data)
  local row = rows[tonumber(data.k) or -1]
  if not row then return end
  row.decayed = true
  for _, icon in pairs(row.icons) do
    icon.info.left = 0
    setIconState(icon)
  end
end

local function redrawRows()
  for _, row in pairs(rows) do
    for _, icon in pairs(row.icons) do setIconState(icon) end
  end
end

local function clearRows()
  for k in pairs(rows) do dropRow(k) end
  rows, rowOrder = {}, {}
  if lootPanel and not lootPanel:isDestroyed() then lootPanel.hint:show() end
end

-- ---------------------------------------------------------------- rule counters and sounds
local noSoundLogged = false
local missingSound = {}
local soundsPreloaded = false

-- true when the file ships in the client; a missing one is logged once and never handed to the engine
local function soundThere(file)
  if not (g_resources and g_resources.fileExists) then return true end
  local ok, there = pcall(g_resources.fileExists, file)
  if not ok or there then return true end
  if not missingSound[file] then
    missingSound[file] = true
    g_logger.warning('[lootfilter] sound file missing: ' .. file)
  end
  return false
end

-- The engine plays a sound that was not preloaded by streaming it through refilled buffers, which is what logged
-- "unable to refill audio buffer ... Invalid Name" (and kept a source alive) in the field. These files are small
-- (a few KB, decoded under the engine's 100000 byte cache), so load them once into buffers and every play is a plain one.
local function preloadSounds()
  if soundsPreloaded or not (g_sounds and g_sounds.preload) then return end
  soundsPreloaded = true
  for i = 1, #L.SOUNDS do
    local file = L.soundFile(i)
    if file and soundThere(file) then pcall(g_sounds.preload, file) end
  end
end

local function playFile(file, gain, rule)
  if not file then return false end
  lastPlayed = { file = file, gain = gain, rule = rule, at = os.time(), played = false }
  if not g_sounds then
    -- a client built without its sound framework (CMake FRAMEWORK_SOUND, client base-patch 0032)
    if not noSoundLogged then
      noSoundLogged = true
      g_logger.warning('[lootfilter] this client has no sound support (g_sounds): rule sounds are not played')
    end
    return false
  end
  if not soundThere(file) then return false end
  preloadSounds()
  -- O1036: through game_chaossound (the rule's gain x the game volume and the client's channel gain; two alerts sound
  -- together); without it g_sounds.play at the Effect channel's gain (never the channel's play: it cuts the sound before)
  local snd = modules and modules.game_chaossound
  if snd and type(snd.playOther) == 'function' then
    local ok, played = pcall(snd.playOther, file, gain, { volume = true, ms = 2000, key = 'lootfilter' })
    if not ok then g_logger.warning('[lootfilter] sound ' .. file .. ': ' .. tostring(played)) end
    lastPlayed.played = ok and played == true
    return ok
  end
  local channel = g_sounds.getChannel and SoundChannels and g_sounds.getChannel(SoundChannels.Effect)
  if channel and channel.getGain then
    local okg, cg = pcall(channel.getGain, channel)
    if okg and type(cg) == 'number' then gain = (tonumber(gain) or 1) * math.max(0, math.min(1, cg)) end
  end
  local ok, err = pcall(g_sounds.play, file, 0, gain)
  if not ok then g_logger.warning('[lootfilter] sound ' .. file .. ': ' .. tostring(err)) end
  lastPlayed.played = ok and err ~= nil -- the source (nil when audio is off or the channel disabled)
  return ok
end

-- true when a rule sound was chosen for the kill (it plays unless the client has no sound: the alert was meant)
playKillSound = function(hits)
  local file, gain, rule = L.pickSound(hits, snd)
  if file then playFile(file, gain, rule) end
  return file ~= nil
end

-- game_chaossound (O238): the kill's rare-drop lines, and whether this module's own rule sound went off for it, so a rare
-- drop is announced once
tellGameSound = function(data, alerted)
  local cs = modules.game_chaossound
  if cs and cs.onLootKill then pcall(cs.onLootKill, data, alerted) end
  -- O411: game_chaosshots takes a screenshot of a Legendary, Divine or unique drop (Options > Misc. > Screenshot)
  local shots = modules.game_chaosshots
  if shots and shots.onLootKill then pcall(shots.onLootKill, data) end
end

local function notifyHunt()
  local hunt = modules.game_hunt
  if hunt and hunt.onLootFilterCounts then pcall(hunt.onLootFilterCounts) end
end

local function refreshRules()
  if not window or not ui.ruleRows then return end
  local p = ui
  updatingUi = true
  for _, r in ipairs(L.RULES) do
    local row = ruleRows[r.key]
    if row then
      row.count:setText(L.countLine(counts, r.key))
      row.sound:setCurrentIndex((snd.rules[r.key] or 0) + 1)
    end
  end
  p.volumeCombo:setCurrentIndex(math.floor((snd.vol or 0) / 10) + 1)
  p.muteCheck:setChecked(snd.mute)
  p.huntCheck:setChecked(snd.hunt)
  for _, row in pairs(ruleRows) do row.play:setEnabled(not snd.mute and (snd.vol or 0) > 0) end
  updatingUi = false
end

local function scheduleSoundSave()
  if soundSaveEvent then removeEvent(soundSaveEvent) end
  soundSaveEvent = scheduleEvent(function()
    soundSaveEvent = nil
    send('sound', { s = snd })
  end, 250)
end

local function onSoundUi()
  if updatingUi or not window then return end
  local p = ui
  for _, r in ipairs(L.RULES) do
    local row = ruleRows[r.key]
    local o = row and row.sound:getCurrentOption()
    if o then snd.rules[r.key] = tonumber(o.data) or 0 end
  end
  local v = p.volumeCombo:getCurrentOption()
  snd.vol = v and tonumber(v.data) or snd.vol
  snd.mute = p.muteCheck:isChecked()
  snd.hunt = p.huntCheck:isChecked()
  refreshRules()
  notifyHunt()
  scheduleSoundSave()
end

local function buildRules()
  if not window or not ui.ruleRows then return end
  local p = ui
  p.ruleRows:destroyChildren()
  ruleRows = {}
  updatingUi = true
  for _, r in ipairs(L.RULES) do
    local row = g_ui.createWidget('LootFilterRuleRow', p.ruleRows)
    row:setId('rule_' .. r.key)
    row.name:setText(tr(r.name))
    row.name:setColor(r.color)
    row.sound:addOption(tr('No sound'), 0)
    for i, x in ipairs(L.SOUNDS) do row.sound:addOption(tr(x.name), i) end
    local key = r.key
    row.sound.onOptionChange = safe('ui', onSoundUi)
    row.play.onClick = function()
      playFile(L.soundFile(snd.rules[key]), (snd.vol or 0) / 100, key)
    end
    row.reset.onClick = function() send('reset', { scope = 'all', rule = key }) end
    ruleRows[key] = row
  end
  p.volumeCombo:clearOptions()
  for v = 0, 100, 10 do p.volumeCombo:addOption(v .. '%', v) end
  updatingUi = false
  p.volumeCombo.onOptionChange = safe('ui', onSoundUi)
  p.muteCheck.onCheckChange = safe('ui', onSoundUi)
  p.huntCheck.onCheckChange = safe('ui', onSoundUi)
  refreshRules()
end

onCounts = function(data)
  counts = { session = L.counts(data.session), total = L.counts(data.total) }
  refreshRules()
  notifyHunt()
end

function resetCounters(scope)
  if scope ~= 'total' then
    send('reset', { scope = 'session' })
    return
  end
  local box
  local function close() if box then box:destroy() box = nil end end
  local function yes() close() send('reset', { scope = 'total' }) end
  if displayGeneralBox then
    box = displayGeneralBox(tr('Reset totals'), tr('Set the total of every rule back to zero?'),
      { { text = tr('Yes'), callback = yes }, { text = tr('No'), callback = close }, anchor = AnchorHorizontalCenter }, yes, close)
  else
    yes()
  end
end

-- the counters for the Hunt Tracker: {show, rows = L.huntRows}
function getCounters()
  return { show = snd.hunt and true or false, rows = L.huntRows(counts) }
end

function getLastSound()
  return lastPlayed
end

-- ---------------------------------------------------------------- window
local function rarityCombo(combo, offText, value, suffix)
  combo:clearOptions()
  combo:addOption(offText, 0)
  local at = 1
  for i, id in ipairs(L.RARITY_IDS) do
    combo:addOption(L.rarityName(id) .. (suffix or ''), id)
    if id == L.canon(value) then at = i + 1 end
  end
  combo:setCurrentIndex(at)
end

-- modifier tier threshold: Off, T1+ .. T8+
local function tierCombo(combo, value)
  combo:clearOptions()
  combo:addOption(tr('Off'), 0)
  for t = 1, L.MAX_TIER do
    combo:addOption(string.format('T%d+', t), t)
  end
  combo:setCurrentIndex((value or 0) + 1)
end

local function scheduleSave()
  if saveEvent then removeEvent(saveEvent) end
  saveEvent = scheduleEvent(function()
    saveEvent = nil
    send('set', { s = settings })
  end, 250)
end

local function buildPreview()
  if not window then return end
  local panel = ui.preview
  panel:destroyChildren()
  local gear = tonumber(samples.gear) or 0
  local entries = {}
  entries[#entries + 1] = { id = gear, r = 0, g = 'equipment', nm = tr('Gear without rarity') }
  for _, id in ipairs(L.RARITY_IDS) do
    entries[#entries + 1] = { id = gear, r = id, g = 'equipment', nm = tr('%s gear', L.rarityName(id)) }
  end
  if (settings.tier or 0) > 0 then
    entries[#entries + 1] = { id = gear, r = 1, t = settings.tier, g = 'equipment',
      nm = string.format(tr('Common gear with a T%d modifier'), settings.tier) }
  end
  entries[#entries + 1] = { id = tonumber(samples.unique) or gear, u = 1, g = 'equipment', nm = tr('A unique') }
  entries[#entries + 1] = { id = tonumber(samples.orb) or 0, o = 1, g = 'currency', nm = tr('An orb') }
  entries[#entries + 1] = { id = tonumber(samples.coin) or 0, g = 'currency', nm = tr('Coins') }
  entries[#entries + 1] = { id = tonumber(samples.supply) or 0, g = 'supplies', nm = tr('A potion') }
  entries[#entries + 1] = { id = tonumber(samples.other) or 0, g = 'other', nm = tr('Other loot') }
  for _, e in ipairs(entries) do
    local w = g_ui.createWidget('LootFilterPreview', panel)
    w:setItemId(e.id)
    w:setVirtual(true)
    local state = L.classify(e, settings)
    w:setTooltip(L.label(e) .. '\n' .. (state == 'highlight' and tr('glows') or state == 'dim' and tr('dimmed') or tr('shown')))
    decorate(w, e, true, false)
  end
end

local function refreshWindow()
  if not window then return end
  updatingUi = true
  rarityCombo(ui.highlightCombo, tr('Off'), settings.highlight, '+')
  rarityCombo(ui.dimCombo, tr('Off'), settings.dim)
  if ui.tierCombo then tierCombo(ui.tierCombo, settings.tier) end
  local routeBox = ui.routes
  for _, r in ipairs(L.ROUTE_ROWS) do
    local row = routeBox and routeBox:getChildById(r.key)
    if row then
      row.action:clearOptions()
      local at = 1
      for i, a in ipairs(L.routeActions(r.key)) do
        row.action:addOption(tr(L.ACTION_NAMES[a]), a)
        if a == settings.routes[r.key] then at = i end
      end
      row.action:setCurrentIndex(at)
    end
  end
  for _, c in ipairs(L.CATEGORIES) do
    ui['show_' .. c]:setChecked(settings.show[c])
  end
  ui.icons:setChecked(settings.icons)
  ui.notify:setChecked(settings.notify)
  ui.presets:destroyChildren()
  for _, p in ipairs(presets) do
    local b = g_ui.createWidget('LootFilterPreset', ui.presets)
    b:setText(p.name or p.key)
    b:setTooltip(p.desc or '')
    local key = p.key
    b.onClick = function() send('preset', { name = key }) end
    b.onHoverChange = function(_, hovered)
      if window then ui.presetInfo:setText(hovered and (p.desc or '') or '') end
    end
  end
  updatingUi = false
  buildPreview()
end

local function onUiChange()
  if updatingUi or not window then return end
  local function comboValue(c)
    return tonumber(c:getCurrentOption() and c:getCurrentOption().data) or 0
  end
  settings.highlight = comboValue(ui.highlightCombo)
  settings.dim = comboValue(ui.dimCombo)
  if ui.tierCombo then settings.tier = comboValue(ui.tierCombo) end
  local routeBox = ui.routes
  local routes = {}
  for _, r in ipairs(L.ROUTE_ROWS) do
    local row = routeBox and routeBox:getChildById(r.key)
    local opt = row and row.action:getCurrentOption()
    routes[r.key] = opt and opt.data or settings.routes[r.key]
  end
  settings.routes = L.sanitizeRoutes(routes)
  for _, c in ipairs(L.CATEGORIES) do
    settings.show[c] = ui['show_' .. c]:isChecked()
  end
  settings.icons = ui.icons:isChecked()
  settings.notify = ui.notify:isChecked()
  buildPreview()
  redrawContainers()
  redrawRows()
  updatePanelVisibility()
  scheduleSave()
end

local function onSettings(data)
  settings = L.normalize(data.s)
  presets = {} -- tables with a key (sent back by a click); anything else is left out
  for _, p in ipairs(list(data.presets)) do
    if type(p) == 'table' and type(p.key) == 'string' then presets[#presets + 1] = p end
  end
  if type(data.samples) == 'table' then samples = data.samples end
  if type(data.snd) == 'table' then snd = L.normalizeSound(data.snd) end
  if type(data.counts) == 'table' then
    counts = { session = L.counts(data.counts.session), total = L.counts(data.counts.total) }
  end
  refreshRules()
  notifyHunt()
  redrawContainers()
  redrawRows()
  ensureLootPanel()
  ensureLootTab()
  applyFeed()
  if window and (window:isVisible() or data.open) then
    refreshWindow()
  end
  if data.open then openLoot('filter', true) end
end

-- registered with registerExtendedJSONOpcode: the message arrives decoded, and a payload over 8192 bytes (the server
-- sends it in parts, Chaos.send) is joined first. A raw string is decoded here (tests).
local function onExtendedOpcode(protocol, opcode, buffer)
  local msg = buffer
  if type(buffer) == 'string' then
    local ok, decoded = pcall(json.decode, buffer)
    if not ok then
      g_logger.error('[lootfilter] invalid JSON: ' .. tostring(decoded))
      return
    end
    msg = decoded
  end
  if type(msg) ~= 'table' then
    g_logger.error('[lootfilter] invalid JSON: ' .. tostring(msg))
    return
  end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'settings' then onSettings(data)
  elseif msg.action == 'peek' then onPeek(data)
  elseif msg.action == 'kill' then onKill(data)
  elseif msg.action == 'update' then onUpdate(data)
  elseif msg.action == 'decay' then onDecay(data)
  elseif msg.action == 'msg' then showFlash({ { text = data.text or '', color = kit('danger.text', '#f07a66') } })
  elseif msg.action == 'code' then onCode(data)
  elseif msg.action == 'counts' then onCounts(data)
  elseif msg.action == 'beam' then -- loot beams over corpses (game_lootbeams draws them)
    local lb = modules.game_lootbeams
    if lb and lb.onBeam then lb.onBeam(data) end
  end
end

-- ---------------------------------------------------------------- the Loot window (UI revamp batch 4, audit H3)
-- One window, one tab row: Filter and Alerts are drawn here; game_autoloot, game_pouches (Auto Seller), game_groundlabels
-- (with game_lootbeams beside it) and game_dropfeed (inside Alerts) fill the page they own: lootPage(key) gives them its
-- widget, registerPage(key, {onShow, onHide}) tells them when it opens (a tab click: they ask their server for fresh
-- data) and closes. openLoot(key, quiet) shows the window on a page (quiet: no onShow, the answer of a request opens it).
local PAGES = { 'filter', 'alerts', 'autoloot', 'autosell', 'labels', 'splitter' }
local HOW = { filter = 'lootfilter', alerts = 'lootfilter', autoloot = 'autoloot' } -- the "?" card of a page
local pageHooks = {}
local currentPage = 'filter'

local function validPage(key)
  for _, p in ipairs(PAGES) do if p == key then return key end end
  return nil
end

local function runHooks(key, name)
  for _, h in ipairs(pageHooks[key] or {}) do
    if type(h[name]) == 'function' then
      local ok, err = pcall(h[name])
      if not ok then g_logger.warning('[lootfilter] page ' .. key .. ' ' .. name .. ': ' .. tostring(err)) end
    end
  end
end

-- the widget a module fills: the page of `key`, or 'feed' (the drops of other players, inside Alerts)
function lootPage(key)
  if not window then return nil end
  if key == 'feed' then return ui.feedHost end -- the Drop Feed card of the Alerts page (game_dropfeed)
  if key == 'labels' then return ui.labelsHost end -- the left half of Labels and beams (game_groundlabels)
  if key == 'beams' then return ui.beamsHost end -- its right half (game_lootbeams)
  return validPage(key) and ui[key .. 'Page'] or nil
end

function registerPage(key, hooks)
  if type(hooks) ~= 'table' then return end
  pageHooks[key] = pageHooks[key] or {}
  table.insert(pageHooks[key], hooks)
end

function unregisterPage(key, hooks)
  for i, h in ipairs(pageHooks[key] or {}) do
    if h == hooks then table.remove(pageHooks[key], i) return end
  end
end

-- the window is open (on the page `key` when given)
function isLootOpen(key)
  if not window or not window:isVisible() then return false end
  return key == nil or currentPage == key
end

function getLootPage()
  return currentPage
end

-- a page another module fills stays greyed out while that module is missing
local function filled(widget)
  local n = widget and widget:getChildCount()
  return type(n) == 'number' and n > 0
end

local function pageReady(key)
  if key == 'filter' or key == 'alerts' or key == 'splitter' then return true end
  if key == 'labels' then return filled(ui.labelsHost) or filled(ui.beamsHost) end
  return filled(ui[key .. 'Page'])
end

local function selectPage(key)
  if window:isVisible() and currentPage ~= key then runHooks(currentPage, 'onHide') end
  currentPage = key
  for _, p in ipairs(PAGES) do
    local page, tab = ui[p .. 'Page'], ui[p .. 'Tab']
    if page then page:setVisible(p == key) end
    if tab then
      tab:setChecked(p == key)
      tab:setEnabled(pageReady(p))
    end
  end
  local how = modules.game_howitworks
  if how then
    if HOW[key] then pcall(how.attach, window, HOW[key]) else pcall(how.detach, window) end
  end
  if ui.splitterButton then ui.splitterButton:setEnabled(modules.game_lootsplitter ~= nil) end
end

-- the Filter page's short layout (LootFilterLogic.shortLayout): chosen from the screen's room, not $mobile, which a
-- desktop window of 960 x 540 never takes. Every change is undone when the room grows back.
local filterShort = false
local function applyFilterLayout()
  if not window then return end
  local room = ChaosTheme and ChaosTheme.screenRoom and ChaosTheme.screenRoom() or nil
  local short = LootFilterLogic.shortLayout(room)
  if short == filterShort then return end
  filterShort = short
  local function w(id) return window:recursiveGetChildById(id) end
  local heading, presets, info = w('presetHeading'), w('presets'), w('presetInfo')
  local corpse, code, export, import = w('corpseCard'), w('codeEdit'), w('exportButton'), w('importButton')
  local pHeading, saved, pouch = w('previewHeading'), w('savedLabel'), w('pouchButton')
  if not (heading and presets and info and corpse and code and export and import and pHeading and saved and pouch) then
    return
  end
  presets:breakAnchors()
  import:breakAnchors()
  pouch:breakAnchors()
  presets:addAnchor(AnchorRight, 'parent', AnchorRight)
  import:addAnchor(AnchorTop, 'corpseCard', AnchorBottom)
  if short then
    -- the Presets heading and its buttons on one row
    presets:addAnchor(AnchorTop, 'presetHeading', AnchorTop)
    presets:addAnchor(AnchorLeft, 'presetHeading', AnchorRight)
    presets:setMarginTop(0)
    presets:setMarginLeft(8)
    info:setHeight(0)
    info:setMarginTop(0)
    info:setVisible(false)
    -- the Loot Bag button at the right end of the code row, the saved note in the Preview heading's tooltip
    pouch:addAnchor(AnchorTop, 'corpseCard', AnchorBottom)
    pouch:addAnchor(AnchorRight, 'parent', AnchorRight)
    import:addAnchor(AnchorRight, 'pouchButton', AnchorLeft)
    import:setMarginRight(8)
    saved:setVisible(false)
    pHeading:setTooltip(tr('Changes are saved on your character at once.'))
    for _, x in ipairs({ corpse, code, export, import, pouch }) do x:setMarginTop(4) end
    pHeading:setMarginTop(4)
  else
    presets:addAnchor(AnchorTop, 'presetHeading', AnchorBottom)
    presets:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    presets:setMarginTop(4)
    presets:setMarginLeft(0)
    info:setHeight(14)
    info:setMarginTop(2)
    info:setVisible(true)
    pouch:addAnchor(AnchorBottom, 'parent', AnchorBottom)
    pouch:addAnchor(AnchorRight, 'parent', AnchorRight)
    pouch:setMarginTop(0)
    import:addAnchor(AnchorRight, 'parent', AnchorRight)
    import:setMarginRight(0)
    saved:setVisible(true)
    pHeading:removeTooltip()
    for _, x in ipairs({ corpse, code, export, import }) do x:setMarginTop(8) end
    pHeading:setMarginTop(10)
  end
end

function openLoot(key, quiet)
  if not window then return end
  key = validPage(key) or 'filter'
  if not pageReady(key) then key = 'filter' end
  applyFilterLayout()
  selectPage(key)
  if key == 'filter' or key == 'alerts' then refreshWindow() end
  window:show()
  window:raise()
  window:focus()
  if not quiet then runHooks(key, 'onShow') end
end

function show()
  openLoot('filter', true)
end

function hide()
  if window and window:isVisible() then
    runHooks(currentPage, 'onHide')
    window:hide()
  end
end

function toggle()
  if not window then return end
  if isLootOpen('filter') then
    hide()
  else
    send('open') -- the server answers with the settings (open = true): the Filter page
  end
end

-- the Loot Splitter is the base module's own window (the base tree is not ours to change)
function openSplitter()
  local m = modules.game_lootsplitter
  if not m then return end
  for _, fn in ipairs({ 'show', 'toggle' }) do
    if type(m[fn]) == 'function' then
      pcall(m[fn])
      return
    end
  end
end

-- the filter settings as the client has them (game_groundlabels labels ground items by the same rules)
function getSettings()
  return settings
end

-- O869: the shareable loot filter code. Export asks the server (it packs the settings it holds) and copies the answer;
-- Import sends the pasted text, the server checks it and answers with the settings and a message.
function exportCode()
  send('export')
end

function importCode()
  if not window then return end
  local text = ui.codeEdit:getText() or ''
  text = text:gsub('^%s+', ''):gsub('%s+$', '')
  if text == '' then
    showFlash({ { text = tr('Paste a loot filter code first.'), color = kit('danger.text', '#f07a66') } })
    return
  end
  send('import', { code = text })
end

function onCode(data)
  local code = type(data.code) == 'string' and data.code or ''
  if code == '' then return end
  if window then ui.codeEdit:setText(code) end
  if g_window and g_window.setClipboardText then
    g_window.setClipboardText(code)
    showFlash({ { text = tr('Loot filter code copied: %s', code), color = kit('success', '#5fb35a') } })
  end
end

local syncEvent

local function onGameStart()
  preloadSounds()
  peekData = {}
  clearRows()
  local player = g_game.getLocalPlayer()
  feedCharacter = player and player:getName() or nil
  local ok, node = pcall(g_settings.getNode, L.FEED_NODE)
  feed = L.feedSettings(ok and node or nil, feedCharacter)
  ensureLootPanel()
  applyFeed()
  -- ask for the settings (the server also pushes them after login; an older server simply never answers)
  if syncEvent then removeEvent(syncEvent) end
  syncEvent = scheduleEvent(function()
    syncEvent = nil
    if g_game.isOnline() then send('sync') end
  end, 1000)
end

local function onGameEnd()
  hide()
  feedDrag = nil
  if feedWin and not feedWin:isDestroyed() then feedWin:hide() end
  feedCharacter = nil
  if syncEvent then removeEvent(syncEvent) syncEvent = nil end
  for _, e in pairs(peekEvents) do removeEvent(e) end
  peekEvents = {}
  if saveEvent then removeEvent(saveEvent) saveEvent = nil end
  if soundSaveEvent then removeEvent(soundSaveEvent) soundSaveEvent = nil end
  peekData = {}
  clearRows()
  if flashLabel and not flashLabel:isDestroyed() then flashLabel:hide() end
end

function init()
  handlers.container = {
    onOpen = safe('open', onContainerOpen), onClose = safe('close', onContainerClose),
    onAddItem = safe('add', onContainerChange), onRemoveItem = safe('remove', onContainerChange),
    onUpdateItem = safe('update', onContainerChange), onSizeChange = safe('size', onContainerChange)
  }
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  handlers.tab = safe('tab', updatePanelVisibility)
  handlers.opcode = safe('opcode', onExtendedOpcode)

  local ok, loaded = pcall(g_ui.displayUI, 'lootfilter')
  if ok and loaded then
    window = loaded
    filterShort = false
    ui = {}
    for _, id in ipairs({ 'highlightCombo', 'dimCombo', 'tierCombo', 'routes', 'icons', 'notify', 'presets', 'presetInfo',
        'preview', 'codeEdit', 'ruleRows', 'volumeCombo', 'muteCheck', 'huntCheck', 'feedHost', 'splitterButton',
        'labelsHost', 'beamsHost', 'show_equipment', 'show_currency', 'show_supplies', 'show_other' }) do
      ui[id] = window:recursiveGetChildById(id)
    end
    for _, p in ipairs(PAGES) do
      ui[p .. 'Page'] = window:recursiveGetChildById(p .. 'Page')
      ui[p .. 'Tab'] = window:recursiveGetChildById(p .. 'Tab')
    end
    window:hide()
    selectPage('filter') -- also the "?" card (game_howitworks) of the page
    local function hook(widget, field, fn)
      if widget then widget[field] = safe('ui', fn) end
    end
    hook(ui.highlightCombo, 'onOptionChange', onUiChange)
    hook(ui.dimCombo, 'onOptionChange', onUiChange)
    hook(ui.tierCombo, 'onOptionChange', onUiChange)
    if ui.routes then
      for _, r in ipairs(L.ROUTE_ROWS) do
        local row = g_ui.createWidget('LootFilterRouteRow', ui.routes)
        row:setId(r.key)
        row.name:setText(tr(r.name))
        hook(row.action, 'onOptionChange', onUiChange)
      end
    end
    for _, c in ipairs(L.CATEGORIES) do
      hook(ui['show_' .. c], 'onCheckChange', onUiChange)
    end
    hook(ui.icons, 'onCheckChange', onUiChange)
    hook(ui.notify, 'onCheckChange', onUiChange)
    local okR, errR = pcall(buildRules)
    if not okR then g_logger.warning('[lootfilter] rule counters panel: ' .. tostring(errR)) end
  else
    window = nil
    g_logger.warning('[lootfilter] window not loaded (theme styles missing?): ' .. tostring(loaded))
  end
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, handlers.opcode)
  connect(Container, handlers.container)
  connect(g_game, handlers.game)
  handlers.root = safe('root', placeFeed) -- the client window changed size: the feed stays on screen
  local gi = modules.game_interface
  local root = gi and gi.getRootPanel and gi.getRootPanel()
  if root then connect(root, { onGeometryChange = handlers.root }) end
  if g_game.isOnline() then handlers.game.onGameStart() end
end

function terminate()
  if handlers.container then disconnect(Container, handlers.container) end
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  for _, e in pairs(peekEvents) do removeEvent(e) end
  peekEvents = {}
  if syncEvent then removeEvent(syncEvent) syncEvent = nil end
  if saveEvent then removeEvent(saveEvent) saveEvent = nil end
  if soundSaveEvent then removeEvent(soundSaveEvent) soundSaveEvent = nil end
  ruleRows = {}
  if flashEvent then removeEvent(flashEvent) flashEvent = nil end
  local chat = getChat()
  if chat and chat.tabBar and handlers.tab then pcall(disconnect, chat.tabBar, { onTabChange = handlers.tab }) end
  clearRows()
  if lootPanel and not lootPanel:isDestroyed() then lootPanel:destroy() end
  lootPanel = nil
  local gi = modules.game_interface
  local root = gi and gi.getRootPanel and gi.getRootPanel()
  if root and handlers.root then pcall(disconnect, root, { onGeometryChange = handlers.root }) end
  if feedWin and not feedWin:isDestroyed() then feedWin:destroy() end
  feedWin, feedDrag = nil, nil
  if flashLabel and not flashLabel:isDestroyed() then flashLabel:destroy() end
  flashLabel = nil
  if window then window:destroy() window = nil end
  ui = {}
  pageHooks = {}
  handlers = {}
end
