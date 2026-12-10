-- Cosmetics (server: server/data/scripts/chaos/cosmetics.lua, extended opcode 225, JSON {action, data}).
--   client -> server  open | select {kind, id, line} | preview {id} | hello (once in the game) | close
--   server -> client  state {open, line, lineName, rows, collection, score}   style {accent}   colors {names, full}
--                     looks {names, full}   tryfx {kind, art, pulse, look}   result {ok, text}
-- The page (Character > Cosmetics: the Cosmetics tab of the Wardrobe, game_outfitextras hosts it since UI revamp batch
-- 12; a rail of kinds, the list, the detail): spell effect skins of the character's class line, kill effects, loot label
-- accents, chat name colours, footprints and outlines; unlocks are account-wide, the choice per character. Preview
-- plays the effects for this player only (the server sends them); colours show a sample here; footprints and outlines
-- show on the character for a few seconds (game_cosmeticfx). The Collection tab lists the exclusives of every visual
-- kind (server exclusives.lua): never sold, earned from an achievement or a rare boss drop, and where each is chosen.
-- Two things this module draws itself:
--   * chat name colours: the stock console (game_console) Message:updateLabel is wrapped; in a player's line only the
--     speaker's name gets the colour the server sent (item link colours of game_chatlinks stay: this module loads after
--     it and reads the parts it drew);
--   * the loot label accent: handed to game_groundlabels (setAccent), which keeps the rarity colours.
-- Footprints and outlines are drawn by game_cosmeticfx: "looks" and "tryfx" are handed to it (setLooks, showPreview).
-- Head pieces and capes (O747, client pair 83): the h / c of "looks" go to the engine by name (setCreatureWear, base patch
-- 0210); a tryfx with a look puts the piece on the player's own character for a few seconds. Their rail rows show only
-- with rows.
-- The Wardrobe's look preview (game_lookpreview, host.wardrobePreview(); touched only while this page is shown) plays a
-- row's effects in a loop (the row's `play`: spell skins and kill effects, the default effects too with "Compare with
-- default"), walks the character over a
-- footprint's prints and draws an outline on it. List icons: a generated picture of the row's main effect
-- (images/fx/<name>.png, client/tools/sprites/gen_cosmetic_fx_icons.py), else its best frame from the sprites.
-- The collection score (server collection.lua): `state.score` shows in a strip above the lists (score, next reward) and as
-- the first row of the Collection tab (every milestone with its reward, and where the points come from).
-- Every tab follows game_unlocks (one rule for every appearance list): rows not owned are greyed out with their source
-- in the tooltip, cannot be used, and "Only mine" (kept per character and tab) hides them.
-- The server's "wardrobe" answer (wardrobe.lua, the full outfit catalogue) comes on this opcode and goes to
-- game_unlocks for the Customise Character window.

local OPCODE = 225
local CL = CosmeticsLogic

local window -- the Cosmetics page (CosmPage) inside the Wardrobe
local hooks
local state
local currentTab = 'spellskin'
local selectedId
local rowWidgets = {}
local tabButtons = {}
local names = {} -- chat name colours: character name -> '#rrggbb'
local settingBox = false -- the window sets the checkbox itself (not the player)
local accent -- the character's own label accent
local original = {}
local watchLine -- forward: defined with the animated chat colours below

-- the Wardrobe of game_outfitextras hosts the page and its look preview
local function host() return modules.game_outfitextras end
local function isOpen()
  local h = host()
  return window ~= nil and h ~= nil and h.isWardrobeOpen ~= nil and h.isWardrobeOpen('cosmetics') or false
end

-- the shared look preview while this page is shown (another tab or a closed Wardrobe: nil)
local function pv()
  if not isOpen() then return nil end
  local h = host()
  return h.wardrobePreview and h.wardrobePreview() or nil
end

local function safe(name, fn)
  local reported = false
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported then
        reported = true
        g_logger.warning('[cosmetics] ' .. name .. ': ' .. tostring(res))
      end
      return false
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

local function unlocks()
  local m = modules.game_unlocks
  return m and m.UnlocksCore and m or nil
end

local function tabRows()
  local rows
  if currentTab == 'collection' then
    rows = CL.collectionRows(state and state.collection or {}, nil, state and state.score)
  else
    rows = CL.tabRows(state and state.rows or {}, currentTab, state and state.line, state and state.lineName)
  end
  local u = unlocks()
  if u then rows = u.UnlocksCore.filter(rows, u.onlyMine(currentTab)) end
  return rows
end

local function lp()
  local m = modules.game_lookpreview
  return m and m.LookPreviewCore and m or nil
end

local FX_ICONS = '/modules/game_cosmetics/images/fx'

-- the picture of a row: its main effect (spell skins, kill effects), a footprint's print; nil = the item icon
local function drawIcon(widget, r, size)
  widget:destroyChildren()
  widget:setImageSource('')
  local m = lp()
  if m and type(r.play) == 'table' then
    local spec = m.LookPreviewCore.mainEffect(r.play)
    if spec and m.effectIcon(widget, spec, size, FX_ICONS) then return true end
  end
  if r.kind == 'footprint' and type(r.art) == 'string' and r.id ~= 0 then
    widget:setImageSource('/modules/game_cosmeticfx/images/prints/' .. r.art)
    return true
  end
  if r.kind == 'orbit' and type(r.art) == 'string' and r.art:match('^[%w_]+$') and r.id ~= 0 then
    -- an orbiting aura (O927): its first frame, both halves (client/tools/gen_orbit_art.py)
    widget:setImageSource('/modules/game_cosmeticfx/images/orbits/' .. r.art)
    return true
  end
  return false
end

local function fx()
  local m = modules.game_cosmeticfx
  return m and type(m.showPreview) == 'function' and m or nil
end

local function rowOf(id)
  for _, r in ipairs(tabRows()) do
    if r.id == id then return r end
  end
  return nil
end

-- ---------------------------------------------------------------- the sample under the detail
local function showSample(r)
  local box = window.detail.sample
  box:destroyChildren()
  local kind = r and r.kind or currentTab
  if kind == 'chatcolor' then
    local me = g_game.getLocalPlayer()
    local name = me and me:getName() or 'You'
    local level = me and me:getLevel() or 1
    local text = tr('%s %s [%s]: Hail, ash-walkers!', os.date('%H:%M'), name, level)
    local parts = { text, '#f0f000' } -- the sample copies the console: its yellow (LookPreviewCore CHAT_TEXT)
    local colored = r and CL.validColor(r.color) and CL.colorLine(parts, text, { name = name, level = level },
      { [name] = r.color }) or parts
    local l = g_ui.createWidget('UILabel', box)
    l:setFont('verdana-11px-rounded')
    l:setTextAutoResize(true)
    l:setColoredText(colored)
    box:setBackgroundColor('#1c1a18') -- the console's background (LookPreviewCore CHAT_BG), not a kit surface
  elseif CL.DRAWN[kind] then
    -- the outline is drawn on the character in the shared preview beside the detail; a footprint's print is the
    -- picture the map puts on the ground (the Preview button shows the real thing in the map)
    box:setBackgroundColor('#0c0a08')
    local holder = g_ui.createWidget('UIWidget', box)
    holder:setHeight(56)
    holder:setPhantom(true)
    local art = r and r.id ~= 0 and r.art or nil
    if kind == 'footprint' and art then
      for i, off in ipairs({ -70, 70 }) do
        local p = g_ui.createWidget('UIWidget', holder)
        p:setImageSource('/modules/game_cosmeticfx/images/prints/' .. art)
        p:setSize({ width = 40, height = 40 })
        p:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
        p:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        p:setMarginLeft(off > 0 and off or 0)
        p:setMarginRight(off < 0 and -off or 0)
        -- no setRotation: inside a list a widget's rotation spills onto the rows drawn after it (the store's
        -- Footprints page drew turned, beta 2026-10-20)
        p:setPhantom(true)
      end
    elseif kind == 'footprint' and r and r.id ~= 0 and type(r.e) == 'table' then
      -- an effect footprint (O649): the effect itself, large, from the sprites of the client pair
      local m = lp()
      local spec = m and type(r.play) == 'table' and m.LookPreviewCore.mainEffect(r.play)
      if spec then
        local fxm = fx()
        if fxm and fxm.registerGround then fxm.registerGround(spec.id) end
        local w = g_ui.createWidget('UIWidget', holder)
        w:setSize({ width = 48, height = 48 })
        w:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
        w:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        w:setPhantom(true)
        m.effectIcon(w, spec, 48, FX_ICONS)
      end
    elseif kind == 'orbit' and art then
      -- an orbiting aura (O927): its first frame; the preview beside shows it circling, Preview in the map
      local w = g_ui.createWidget('UIWidget', holder)
      w:setImageSource('/modules/game_cosmeticfx/images/orbits/' .. art)
      w:setSize({ width = 56, height = 56 })
      w:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
      w:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
      w:setPhantom(true)
    end
  elseif kind == 'lootbeam' then
    box:setBackgroundColor('#26201b')
    local bg = r and CL.validColor(r.accent) and r.accent or '#0c0a08'
    for _, s in ipairs(CL.SAMPLE_RARITY) do
      local l = g_ui.createWidget('CosmeticSampleLabel', box)
      l:setText(tr('%s Ashen Blade', tr(s.name)))
      l:setColor(s.color)
      l:setBorderColor(s.color)
      l:setBackgroundColor(bg)
    end
  else
    box:setBackgroundColor('#0c0a08')
    local l = g_ui.createWidget('UILabel', box)
    l:setFont('verdana-11px-rounded')
    l:setTextWrap(true)
    l:setTextAutoResize(true)
    l:setColor('#b5a68e')
    local text = tr('Everyone near you sees the chosen effects.')
    if r and r.id ~= 0 then
      text = type(r.play) == 'table' and #r.play > 0 and
        tr('The picture beside plays these effects. Preview plays them in the game around your character (only you see them).') or
        tr('Preview shows the effects around your character (only you see it).')
    end
    l:setText(text)
  end
end

-- the row's look on the character in the shared preview: outlines, footprints (a note) and the Collection's
-- outfits, mounts, wings, auras and shaders (LookPreviewCore.fromCosmeticRow); other rows: the character as worn
local function optionOf(r)
  local LP = LookPreviewCore or (modules.game_lookpreview and modules.game_lookpreview.LookPreviewCore)
  if not LP then return nil end
  return (LP.fromPlayRow and LP.fromPlayRow(r)) or LP.fromCosmeticRow(r)
end

local function showLook(d, r)
  local preview = pv()
  if preview then preview:setOption(optionOf(r)) end
  if r.collection and optionOf(r) then d.item:setVisible(false) end
  -- the main effect or the print, large, in place of the item (an effect's item was a gem a few pixels big)
  local drawn = not r.collection and drawIcon(d.fxIcon, r, 64)
  d.fxIcon:setVisible(drawn == true)
  if drawn then d.item:setVisible(false) end
end

local function showDetail()
  if not window then return end
  local d = window.detail
  local r = rowOf(selectedId)
  d:setVisible(r ~= nil)
  if not r then return end
  d.item:setVisible(r.item ~= nil)
  if r.item then d.item:setItemId(r.item) end
  showLook(d, r)
  d.nameLabel:setText(r.name .. (r.selected and ('  (' .. tr('in use') .. ')') or ''))
  d.descLabel:setText((r.desc or '') .. (r.collection and r.use and ('\n' .. r.use) or ''))
  -- the collection score lists its milestones and where the points come from: more room than a row's text
  local isScore = r.id == CL.SCORE_ROW
  d.descLabel:setHeight(isScore and 130 or 48)
  d.howLabel:setHeight(isScore and 56 or 34)
  local how = r.how or ''
  if r.id == 0 then
    how = ''
  elseif isScore and r.howEntries then
    -- whole entries per line (V42: the line wrapped inside "Loot labels 1 (4)")
    local label = d.howLabel
    local width = label:getWidth() - label:getPaddingLeft() - label:getPaddingRight()
    local probe = g_ui.createWidget('UILabel', label)
    probe:setFont(label:getFont())
    probe:setTextAutoResize(true)
    probe:setVisible(false)
    local function measure(text)
      probe:setText(text)
      return probe:getTextSize().width
    end
    how = width > 40 and CL.wrapEntries(tr('Unlocked') .. ' - ', r.howEntries, width, measure)
      or (tr('Unlocked') .. ' - ' .. how)
    probe:destroy()
  elseif r.owned then
    how = r.source == 'store' and tr('Unlocked for your account') or (tr('Unlocked') .. ' - ' .. how)
  end
  d.howLabel:setText(how)
  local store = r.source == 'store' and not r.owned
  d.useButton:setVisible(not r.collection and not store) -- the Store takes its place on a locked store row
  local u = unlocks()
  d.useButton:setEnabled(CL.canUse(r) and (not u or u.UnlocksCore.canUse(r)))
  d.previewButton:setVisible(r.preview == true and not r.collection)
  d.storeButton:setVisible(store)
  showSample(r)
  d.sample:setVisible(not r.collection and r.kind ~= 'outline')
end

local function pick(id)
  selectedId = id
  for k, w in pairs(rowWidgets) do
    if k == id then w:focus() end
  end
  showDetail()
end

-- a row's second line cut with "..." to its width: the source text ran under the list's edge and was cut mid-letter
-- ("Rewards for owning cosmeti|", seen in a client 2026-11-27, V42); the detail pane shows the whole text
local function fitLabel(label, text)
  label:setText(text)
  local width = label:getWidth()
  if width <= 10 or label:getTextSize().width <= width then return end
  local cut = #text
  while cut > 1 do
    cut = cut - 1
    label:setText(text:sub(1, cut):gsub('%s+$', '') .. '...')
    if label:getTextSize().width <= width then return end
  end
end

local function fitRows()
  for _, row in pairs(rowWidgets) do
    if not row:isDestroyed() and row.subText then fitLabel(row.sub, row.subText) end
  end
end

local function showList()
  if not window or not state then return end
  for key, b in pairs(tabButtons) do
    b:setOn(key == currentTab)
    b:setVisible(CL.tabShown(state.rows, key)) -- head pieces and capes: only from pair 83 (O747)
  end
  window.list:destroyChildren()
  rowWidgets = {}
  local rows = tabRows()
  local inUse
  for _, r in ipairs(rows) do
    local row = g_ui.createWidget('CosmeticRow', window.list)
    if r.item then
      row.item:setItemId(r.item)
    else
      row.item:setVisible(false)
    end
    if drawIcon(row.fx, r, 32) then
      row.item:setVisible(false)
      row.fx:setVisible(true)
    end
    local swatch = r.color or r.accent
    if swatch and CL.validColor(swatch) then
      row.item:setVisible(false)
      row.swatch:setVisible(true)
      row.swatch:setBackgroundColor(swatch)
    end
    -- the row in use says so on its own line (CL.subText 'In use'); no marker after the name (a stray '*', UI tour)
    row.name:setText(r.name)
    row.subText = CL.subText(r)
    row.sub:setText(row.subText)
    if not r.owned or r.otherLine then
      row.name:setColor('#9b8c77') -- text.muted
    end
    local u = unlocks()
    if u then
      u.styleEntry(row, r) -- greyed when locked, the source in the tooltip
    elseif not r.owned then
      row:setOpacity(0.45)
    end
    if r.otherLine then row.item:setOpacity(0.45) row.fx:setOpacity(0.45) end
    if r.selected then inUse = r.id end
    local id = r.id
    row.onClick = function() pick(id) end
    row.onHoverChange = function(_, hovered)
      local preview = pv()
      if not preview then return end
      if hovered then preview:setHover(optionOf(r)) else preview:clearHover() end
    end
    rowWidgets[id] = row
  end
  local status = currentTab == 'spellskin' and (type(state.lineName) == 'string' and (tr('Your class line: ') .. state.lineName) or
    tr('Your class has no spell skins yet.')) or tr('Unlocks are for your whole account; each character chooses.')
  if CL.DRAWN[currentTab] then
    status = tr('Account-wide; each character chooses.') -- room for the checkbox beside it
  elseif currentTab == 'collection' then
    local have, all = CL.collectionCount(state.collection)
    -- (tr() formats its text: no % in it)
    status = tr('Earned') .. ' ' .. have .. ' / ' .. all .. ' ' .. tr('(never sold)')
  end
  window.statusLabel:setText(status)
  addEvent(fitRows) -- after the layout pass: the labels have their width then
  local u = unlocks()
  window.onlyMineBox:setVisible(u ~= nil)
  if u then
    u.bindOnlyMine(window.onlyMineBox, currentTab, function() showList() end)
  end
  -- footprints, outlines and orbiting auras: hide other players' ones (this client only)
  local box = window.othersBox
  local m = fx()
  box:setVisible(CL.DRAWN[currentTab] == true and m ~= nil)
  if CL.DRAWN[currentTab] and m then
    local st = m.getSettings()
    local other = CL.OTHERS[currentTab]
    box:setText(tr(other.text))
    settingBox = true -- the onCheckChange below is ours, not the player's
    box:setChecked(st[other.key] ~= false)
    settingBox = false
  end
  -- the strip above the lists: the collection score and the next reward (server collection.lua)
  window.scoreLabel:setText(state.score and CL.scoreLine(state.score) or '')
  window.scoreLabel:setVisible(state.score ~= nil)
  pick(rowOf(selectedId) and selectedId or inUse or (currentTab == 'collection' and rowOf(CL.SCORE_ROW) and CL.SCORE_ROW) or 0)
end

function selectTab(key)
  currentTab = key
  selectedId = nil
  showList()
end

function show()
  if not window then return end
  local h = host()
  if h and h.openWardrobe then h.openWardrobe('cosmetics') end
  local preview = pv()
  if preview then preview:refresh() end -- the character may have changed its outfit
  showDetail() -- the row's look on the shared preview
  addEvent(fitRows)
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
  elseif g_game.isOnline() then
    send('open')
  end
end

-- ---------------------------------------------------------------- for the Outfit page of the Wardrobe (game_outfitextras)
-- That page lists the same choices as cards: it reads the rows the server sent, asks for them without opening this page
-- (action "state"), and sends a choice the way Use does. It is told when a new state arrives.
function getState()
  return state
end

function requestState()
  if g_game.isOnline() then send('state') end
end

function selectCosmetic(kind, id, line)
  send('select', { kind = kind, id = id, line = line })
end

local function notifyExtras()
  local m = modules.game_outfitextras
  if m and type(m.onData) == 'function' then
    local ok, err = pcall(m.onData, 'cosmetics')
    if not ok then g_logger.warning('[cosmetics] outfit extras: ' .. tostring(err)) end
  end
end

function useCurrent()
  local r = rowOf(selectedId)
  if r and CL.canUse(r) then
    send('select', { kind = r.kind, id = r.id, line = r.line or (state and state.line) })
  end
end

function previewCurrent()
  local r = rowOf(selectedId)
  if not r or not r.preview then return end
  local m = fx()
  if CL.DRAWN[r.kind] and m then
    -- drawn here, no server round trip; an effect footprint (O649) has no art: its row key names it, `e` is its effect
    m.showPreview(r.kind, r.art or r.key, r.pulse, r.e)
  else
    send('preview', { id = r.id })
  end
end

function onOthersChanged(checked)
  local m = fx()
  if settingBox or not m then return end
  local other = CL.OTHERS[currentTab]
  if other then m.setSetting(other.key, checked) end
end

function openStore()
  local shop = modules.game_shop
  if shop and type(shop.toggle) == 'function' then shop.toggle() end
end

-- ---------------------------------------------------------------- loot label accent (game_groundlabels)
local function pushAccent()
  local gl = modules.game_groundlabels
  if gl and type(gl.setAccent) == 'function' then pcall(gl.setAccent, accent) end
end

-- ---------------------------------------------------------------- chat name colours (game_console)
local function console()
  return modules.game_console
end

-- ---------------------------------------------------------------- animated chat colours (O562, ChatColorFx)
-- The newest MAX_LIVE console lines with an animated name are repainted by one timer; a line that was destroyed or
-- hidden drops out. Where the engine cannot animate (no cycleEvent, setColoredText refusing) or the setting is off the
-- name keeps the flat colour the line was drawn with.
local F = ChatColorFx
local chatFxOn = true
local liveLines, fxEvent = {}, nil

local function clockSeconds()
  return (g_clock and g_clock.millis and g_clock.millis() or 0) / 1000
end

local function chatFxTick()
  local now = clockSeconds()
  local keep = {}
  for _, e in ipairs(liveLines) do
    local l = e.label
    local ok, dead = pcall(function() return l:isDestroyed() end)
    if ok and not dead then
      local shown = pcall(function() return l:isVisible() end) and l:isVisible()
      if shown then
        if not pcall(l.setColoredText, l, F.recolor(e.parts, e.first, e.last, e.style, now)) then
          chatFxOn = false -- the engine refuses: flat colours from now on
          return
        end
      end
      keep[#keep + 1] = e
    end
  end
  liveLines = keep
end

watchLine = function(label, parts, first, last, style)
  if type(cycleEvent) ~= 'function' then return end
  for i, e in ipairs(liveLines) do
    if e.label == label then table.remove(liveLines, i) break end
  end
  liveLines[#liveLines + 1] = { label = label, parts = parts, first = first, last = last, style = style }
  while #liveLines > F.MAX_LIVE do table.remove(liveLines, 1) end
  if not fxEvent then fxEvent = cycleEvent(safe('chatfx', chatFxTick), F.FRAME_MS) end
end

local function stopChatFx()
  if fxEvent then removeEvent(fxEvent) end
  fxEvent, liveLines = nil, {}
end

local function wrappedUpdateLabel(self, label, tab)
  original.updateLabel(self, label, tab)
  if type(self.text) ~= 'string' or not self.name or self.name == '' or not names[self.name] then return end
  local types = MessageTypes or (console() and console().MessageTypes)
  local mt = types and types[self.mode]
  if not mt or mt.npcChat then return end
  local parts = label.chatParts or { self:format(), mt.color or 'white' }
  local t = {}
  for i = 1, #parts - 1, 2 do t[#t + 1] = parts[i] end
  local line = table.concat(t)
  local colored = CL.colorLine(parts, line, { name = self.name, level = self.level }, names)
  if colored then label:setColoredText(colored) end
  -- an animated look (ChatColorFx) repaints the name every FRAME_MS; the static line above is the fallback
  local style = colored and chatFxOn and F.styleOf(names[self.name]) or nil
  if style then
    local first, last = CL.nameRange(line, self.name)
    if first then watchLine(label, parts, first, last, style) end
  end
end

local function hookConsole()
  local c = console()
  if not c or not c.Message or original.updateLabel then return end
  original.updateLabel = c.Message.updateLabel
  c.Message.updateLabel = function(self, label, tab)
    local ok, err = pcall(wrappedUpdateLabel, self, label, tab)
    if not ok then
      g_logger.warning('[cosmetics] updateLabel: ' .. tostring(err))
      if not label.message then original.updateLabel(self, label, tab) end
    end
  end
end

local function unhookConsole()
  local c = console()
  if c and c.Message and original.updateLabel then
    c.Message.updateLabel = original.updateLabel
  end
  original.updateLabel = nil
end

-- ---------------------------------------------------------------- head pieces and capes (O747)
-- the server's "looks" carry each online character's head piece and cape (h, c: client looks of pair 83); the engine
-- draws them by name (base patch 0210: setCreatureWear). An engine without the patch has no such function.
local worn = {} -- character name -> {head, cape}
local tryEvent

local function wearSupported()
  return type(setCreatureWear) == 'function'
end

local function applyWear(data)
  local ch = CL.wearChanges(data)
  if ch.clear then
    worn = {}
    if type(clearCreatureWear) == 'function' then pcall(clearCreatureWear) end
  end
  for _, row in ipairs(ch.list) do
    worn[row[1]] = (row[2] > 0 or row[3] > 0) and { row[2], row[3] } or nil
    if wearSupported() then pcall(setCreatureWear, row[1], row[2], row[3]) end
  end
end

-- the SHOW / Preview button: the piece on the player's own character for a few seconds, then what it really wears
local function tryWear(kind, lookId)
  local me = g_game.getLocalPlayer()
  lookId = tonumber(lookId) or 0
  if not me or not wearSupported() or lookId <= 0 then return end
  local name = me:getName()
  local now = worn[name] or { 0, 0 }
  pcall(setCreatureWear, name, kind == 'head' and lookId or now[1], kind == 'cape' and lookId or now[2])
  if tryEvent then removeEvent(tryEvent) end
  tryEvent = scheduleEvent(function()
    tryEvent = nil
    local back = worn[name] or { 0, 0 }
    if wearSupported() then pcall(setCreatureWear, name, back[1], back[2]) end
  end, 6000)
end

local function clearWear()
  worn = {}
  if tryEvent then removeEvent(tryEvent) end
  tryEvent = nil
  if type(clearCreatureWear) == 'function' then pcall(clearCreatureWear) end
end

-- ---------------------------------------------------------------- protocol
local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    state = data
    showList()
    if data.open then show() end
    notifyExtras()
  elseif msg.action == 'style' then
    accent = CL.validColor(data.accent) and data.accent or nil
    pushAccent()
  elseif msg.action == 'colors' then
    names = CL.mergeColors(names, data)
  elseif msg.action == 'looks' then
    local m = fx()
    if m then m.setLooks(data) end
    applyWear(data)
  elseif msg.action == 'tryfx' then
    local m = fx()
    if m and CL.DRAWN[data.kind] then m.showPreview(data.kind, data.art, data.p or data.pulse, data.e) end
    if CL.WEAR[data.kind] then tryWear(data.kind, data.look) end
  elseif msg.action == 'kdis' then
    -- a dissolve kill effect near you (server cosmetics.lua, O563): game_killdissolve draws the monster's own sprite coming apart
    local m = modules.game_killdissolve
    if m and type(m.onKill) == 'function' then m.onKill(data) end
  elseif msg.action == 'wardrobe' then
    -- the full appearance catalogue (server wardrobe.lua) for the Customise Character window
    local u = unlocks()
    if u then u.setWardrobe(data) end
  elseif msg.action == 'result' then
    if window and data.text then
      window.statusLabel:setText(tostring(data.text))
      window.statusLabel:setColor(data.ok and '#5fb35a' or '#f07a66') -- success / danger.text
      scheduleEvent(function()
        if window then window.statusLabel:setColor('#b5a68e') end
      end, 4000)
    end
  end
end

-- once in the game: ask for the full style, colours and looks (what the server sends from its login event can reach
-- the client before it is in the game and is dropped, and a reconnect into a character still online runs no login
-- event: nobody's outline, footprints or chat colour showed until someone changed theirs)
local function onGameStart()
  scheduleEvent(function()
    if g_game.isOnline() then send('hello') end
  end, 500)
end

local function onGameEnd()
  hide()
  state, selectedId, rowWidgets = nil, nil, {}
  names, accent = {}, nil
  pushAccent()
  clearWear()
end

function init()
  -- the page: built into the Cosmetics tab of the Wardrobe
  pcall(g_ui.importStyle, 'cosmetics')
  local h = host()
  local slot = h and h.wardrobePage and h.wardrobePage('cosmetics')
  local ok, ui = false, 'no Wardrobe page'
  if slot then ok, ui = pcall(g_ui.createWidget, 'CosmPage', slot) end
  if ok and ui then
    window = ui
    -- the rail of kinds (11 kinds, O747: head and cape show only with rows)
    for _, k in ipairs(CL.KINDS) do
      local b = g_ui.createWidget('CosmKindRow', window.tabs)
      b:setText(tr(k.name))
      local key = k.key
      b.onClick = function() selectTab(key) end
      tabButtons[key] = b
    end
    hooks = {
      onShow = function(viaTab)
        if viaTab then
          if g_game.isOnline() then send('open') end
        else
          showDetail()
        end
      end,
    }
    h.registerPage('cosmetics', hooks)
  else
    g_logger.warning('[cosmetics] page not loaded: ' .. tostring(ui))
  end
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  hookConsole()
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  unhookConsole()
  stopChatFx()
  clearWear()
  accent = nil
  pushAccent()
  local h = host()
  if hooks and h and h.unregisterPage then pcall(h.unregisterPage, 'cosmetics', hooks) end
  hooks = nil
  if window then window:destroy() end
  window = nil
  tabButtons, rowWidgets = {}, {}
end
