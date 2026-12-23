-- "How it works" (client/MANIFEST.md): ONE shared card that explains a feature in very plain words: who it is for, the
-- monster levels, what drops, what a death costs, how often. The texts are generated from the server configs
-- (howitworks_data.lua, server/tools/gen_howitworks_data.lua); howcore.lua picks the cards. No opcode.
-- API (modules.game_howitworks), every call is safe to make when the module is missing (guard with the module table):
--   attach(window, key [, moduleName])  a "?" button in the top right of a feature window; key = card key, or nil to use
--                                       the card whose `window` is moduleName (a window of many pages attaches the card
--                                       of the page shown, O732 follow-up)
--   detach(window)                      no "?" button and no first-open card (a page with no card)
--   attachGoal(row, goalKey)            a "?" button in a Next Goals row (only when a card answers that goal)
--   show(key) / showForUnlock(unlockKey) / showForGoal(goalKey)   open the card; true when there is one
--   hasUnlock(unlockKey) / hasGoal(goalKey)                       is there a card for it
--   hide()
--   openAll([key])                      the How it works page of the Help window (game_helpsearch, UI revamp batch 13):
--                                       every card in a list, the given or the last card shown
--   reposition()                        the card left of the side dock again (game_chaosdock calls it when it widens)
-- First open (owner request 2026-11-03): attach() also watches the window; the first time a character sees it, the card
-- opens by itself (once per character and card, settings node chaos_howitworks_seen). The card's check box turns this
-- off for every character (setting chaos_howitworks_auto, on by default). A window with `howQuiet` set opened by itself (O761: the
-- Daily Reward at a first login): no card then, it comes the first time the player opens it.

local H = HowCore
local window
local page       -- the How it works page of the Help window (batch 13)
local pageHooks
local pageKey    -- the card the page shows
local lastKey    -- the card the popup showed last
local LABELS -- filled in init: row id -> heading (literal tr() calls, checked by tools/ci/check_locales.py)

local function lang()
  local l = rawget(_G, 'ChaosLocale')
  return l and l.get and l.get() or 'en'
end

local function convert(s)
  local core = rawget(_G, 'ChaosLocaleCore')
  return core and core.toCp1252 and core.toCp1252(s) or s
end

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function headings()
  return {
    what = tr('What it is'),
    who = tr('Who is it for'),
    levels = tr('Monster levels'),
    drops = tr('What drops'),
    death = tr('If you die'),
    often = tr('How often'),
  }
end

-- ---------------------------------------------------------------- the card window
function hide()
  if alive(window) then window:hide() end
end

-- the card keeps left of the side dock (game_chaosdock, O732) while the dock is open; centred otherwise
local placed = false
local naturalWidth = nil -- the card's own width (it narrows to the room left of a wide dock)
local naturalHeight      -- the card's own height (it gets lower beside a low window, placeBeside)
local function place()
  if not alive(window) then return end
  local dockModule = rawget(_G, 'modules') and modules.game_chaosdock
  local dock = (dockModule and rawget(dockModule, 'ChaosDock')) or rawget(_G, 'ChaosDock')
  local ok, cover = pcall(function() return dock and dock.coverRight and dock.coverRight() or 0 end)
  cover = ok and tonumber(cover) or 0
  if cover <= 0 and not placed then return end
  local parent = window:getParent()
  if not parent then return end
  local pr = parent:getRect()
  naturalWidth = naturalWidth or window:getWidth()
  if naturalHeight and window:getHeight() ~= naturalHeight then window:setHeight(naturalHeight) end
  local x, width = H.cardFit(pr.x, pr.width, naturalWidth, cover)
  local y = math.max(pr.y, pr.y + math.floor((pr.height - window:getHeight()) / 2))
  window:breakAnchors()
  if window:getWidth() ~= width then window:setWidth(width) end
  window:setPosition({ x = x, y = y })
  placed = cover > 0
end

-- the dock calls this when the width it covers changes (it widens for a window after the card opened)
local placeBeside, cardTarget -- the card's placing beside a window, the window it explains
local moving, rePlacing = false, false -- the card moving its window (makeRoom); a re-place waiting on the next frame
function reposition()
  if alive(window) and window:isVisible() then
    pcall(place)
    if placeBeside and cardTarget then pcall(placeBeside, cardTarget) end
  end
end

local besidePlaced = false -- the card stands beside a window (its anchors broken): centre it by hand next time
local cardTitle = nil      -- the card's own title (the window's title bar takes the short form when narrow)

-- the HUD the card keeps clear of: the pieces client_chaos_screenfit weighs (menu bar, plate, hotbar, globes, minimap) and
-- the Next Goals tracker and the chat of the game screen (UI tour 2026-12-10: the card stood over the minimap, over Next
-- Goals and the chat, and the panels of the game screen drew over it)
-- (UI audit 2026-12-16) the floating chat of the action bar layout too: the cards of Pets, Party Finder, Auto Loot,
-- Rifts, Battleground and Siege stood bottom left over it and were cut at the screen's edge
local HUD_EXTRA = { { id = 'goalsTracker', weight = 2 }, { id = 'gameBottomPanel', weight = 2 },
  { id = 'chaosFloatChat', weight = 2 } }
local function hudRects(core)
  local m = rawget(_G, 'modules') and modules.client_chaos_screenfit
  local fn = m and m.hudRects
  if type(fn) ~= 'function' then return {} end
  local ok, list = pcall(fn, not core and HUD_EXTRA or nil)
  return ok and type(list) == 'table' and list or {}
end

-- client_chaos_screenfit's top layer (the toasts) back over the card after it is raised
local function raiseCard()
  window:raise()
  local m = rawget(_G, 'modules') and modules.client_chaos_screenfit
  local fn = m and m.raiseTopLayer
  if type(fn) == 'function' then pcall(fn) end
end

local function dockCover()
  local dockModule = rawget(_G, 'modules') and modules.game_chaosdock
  local dock = (dockModule and rawget(dockModule, 'ChaosDock')) or rawget(_G, 'ChaosDock')
  local ok, cover = pcall(function() return dock and dock.coverRight and dock.coverRight() or 0 end)
  return ok and tonumber(cover) or 0
end

-- the window a "?" of a row or of a page belongs to: up the parents to the card's parent, or to the panel that fills the
-- screen (the game screen's root panel holds Next Goals and the chat: the row's own panel, not the whole screen)
local function ownWindow(target, parent)
  local pr = parent:getRect()
  while alive(target) do
    local up = target:getParent()
    if not up or up == parent then break end
    local r = up:getRect()
    if r.width >= 0.9 * pr.width and r.height >= 0.9 * pr.height then break end
    target = up
  end
  return target
end

-- a narrow card: the full title when it fits, else "How it works" alone (audit 25: the card's own title alone, "Chaos
-- Pact", read as a second copy of the window it explains)
local function setTitle(narrow)
  if not cardTitle then return end
  local full = tr('How it works') .. ': ' .. cardTitle
  window:setText(full)
  if narrow then
    local ok, size = pcall(function() return window:getTextSize() end)
    local room = window:getWidth() - 72 -- the title bar's ornament, the help and close buttons
    if not ok or type(size) ~= 'table' or (size.width or 0) > room then window:setText(tr('How it works')) end
  end
end

local function setBox(on)
  local box = window:getChildById('autoBox')
  if box and box.setVisible then box:setVisible(on) end
end

-- the card where it hides neither the window it explains nor the HUD (HowCore.cardPlace): beside the window in free
-- room, smaller where the room is small, over the window's own bottom right corner when no side has room
placeBeside = function(target)
  local parent = window:getParent()
  if not parent then return end
  local pr = parent:getRect()
  naturalWidth = naturalWidth or window:getWidth()
  naturalHeight = naturalHeight or window:getHeight()
  target = alive(target) and ownWindow(target, parent) or nil
  local okv, shown = pcall(function() return target and target:isVisible() end)
  local beside = alive(target) and okv and shown and target ~= window
  cardTarget = beside and target or nil
  if beside then
    local cover, hud = dockCover(), hudRects()
    local p = H.cardPlace(target:getRect(), naturalWidth, naturalHeight, pr, cover, hud)
    -- no free side (the card would lie on the window, third review 2026-12-10: Rewards, Dungeons, Item Finder): the
    -- window moved sideways the least so the card stands beside it, never one the player placed (chaosMoved)
    if p and (p.mode == 'corner' or p.mode == 'hud') and not target.chaosMoved then
      local room = H.makeRoom(target:getRect(), naturalWidth, naturalHeight, pr, cover, hud, hudRects(true))
      if room then
        moving = true
        pcall(function() target:breakAnchors(); target:setPosition({ x = room.x, y = room.y }) end)
        moving = false
        p = room.card
      end
    end
    if p then
      window:breakAnchors()
      if window:getWidth() ~= p.width then window:setWidth(p.width) end
      if window:getHeight() ~= p.height then window:setHeight(p.height) end
      window:setPosition({ x = p.x, y = p.y })
      -- a small card: the short title and no check box (it stood over the All cards button)
      local narrow = p.width < naturalWidth
      setTitle(narrow)
      setBox(not narrow)
      besidePlaced = true
      window.chaosMoved = true   -- client_chaos_screenfit: its place is chosen, never centred over the window again
      -- the window it explains raised over the card (a click in it) brings the card back on top
      if not target.howCardHook and rawget(_G, 'connect') then
        target.howCardHook = true
        connect(target, { onFocusChange = function(self, focused)
          if focused and cardTarget == self and alive(window) and window:isVisible() then
            local later = rawget(_G, 'addEvent')
            if later then later(function() if alive(window) then raiseCard() end end) else raiseCard() end
          end
        end,
        -- the card goes with the window it explains: left alone it kept the keyboard, and the character did not walk
        onVisibilityChange = function(self, shown)
          if not shown and cardTarget == self then hide() end
        end,
        -- the window moved or resized (dragged, a tab changed its size, screenfit lowered it): the card placed again
        onGeometryChange = function(self)
          if moving or rePlacing or cardTarget ~= self or not (alive(window) and window:isVisible()) then return end
          rePlacing = true
          local later = rawget(_G, 'addEvent')
          local function again()
            rePlacing = false
            if cardTarget == self and alive(window) and window:isVisible() then pcall(placeBeside, self) end
          end
          if later then later(again) else again() end
        end })
      end
      return
    end
  end
  setTitle(false)
  setBox(true)
  if window:getHeight() ~= naturalHeight then window:setHeight(naturalHeight) end
  if besidePlaced and not placed then
    window.chaosMoved = nil
    -- no window to stand beside: centred, never where an earlier card stood
    if window:getWidth() ~= naturalWidth then window:setWidth(naturalWidth) end
    window:breakAnchors()
    window:setPosition({ x = pr.x + math.floor((pr.width - window:getWidth()) / 2),
      y = pr.y + math.max(0, math.floor((pr.height - window:getHeight()) / 2)) })
    besidePlaced = false
  end
end

local function draw(card, target)
  lastKey = card.key
  cardTitle = H.title(card, lang(), convert)
  window:setText(tr('How it works') .. ': ' .. cardTitle)
  local list = window:getChildById('list')
  list:destroyChildren()
  LABELS = headings()
  for _, r in ipairs(H.rows(card, lang(), convert)) do
    local head = g_ui.createWidget('HowRowHead', list)
    head:setText(LABELS[r.id] or r.id)
    local text = g_ui.createWidget('HowRowText', list)
    text:setText(r.text)
  end
  window:show()
  -- whole at once: the fade of client_chaos_uifade left it see-through (passive tree, third review 2026-12-10)
  if window.setOpacity then window:setOpacity(1) end
  pcall(place)
  local ok, err = pcall(placeBeside, target)
  if not ok then g_logger.warning('[howitworks] place: ' .. tostring(err)) end
  -- in front of every window, the one it explains too (the card stood behind it, UI tour 2026-12-10); once more after
  -- the event that opened it, which may raise the window it explains
  raiseCard()
  window:focus()
  local later = rawget(_G, 'addEvent')
  if later then later(function() if alive(window) and window:isVisible() then raiseCard() end end) end
end

local function showCard(card, target)
  if not card or not alive(window) then return false end
  local ok, err = pcall(draw, card, target)
  if not ok then g_logger.warning('[howitworks] ' .. tostring(err)) end
  return ok
end

-- target: the window the card explains (optional): the card stands beside it when there is room
function show(key, target) return showCard(H.find(HowData, key), target) end
local function unlockCard(key)
  if key == 'waystoneatlas' then
    local atlas = modules.game_riftatlas
    if not (atlas and atlas.isWaystoneOn and atlas.isWaystoneOn()) then return nil end
  end
  return H.forUnlock(HowData, key)
end

function showForUnlock(key) return showCard(unlockCard(key)) end
function showForGoal(key) return showCard(H.forGoal(HowData, key)) end
function hasUnlock(key) return unlockCard(key) ~= nil end
function hasGoal(key) return H.forGoal(HowData, key) ~= nil end

-- ---------------------------------------------------------------- first open
local SEEN_NODE, AUTO_KEY = 'chaos_howitworks_seen', 'chaos_howitworks_auto'

function autoOn()
  local st = rawget(_G, 'g_settings')
  if not st then return false end
  if st.exists and not st.exists(AUTO_KEY) then return true end
  return st.getBoolean(AUTO_KEY) and true or false
end

-- V41 / V42 (seen in a client): the card came back after every restart. The seen marks and the check box lived only in
-- the settings in memory, written to disk at a clean exit; a client that is killed, crashes or loses its display never
-- wrote them. Both are on disk at once now (g_settings.save, as game_partyframes and game_dpsmeter do).
local function saveNow(st)
  if st and st.save then pcall(st.save) end
end

function setAuto(on)
  local st = rawget(_G, 'g_settings')
  if st then
    st.set(AUTO_KEY, on and true or false)
    saveNow(st)
  end
end

-- true the first time this character opens the card's window (and remembers it)
local function firstOpen(key)
  local st = rawget(_G, 'g_settings')
  if not st or not autoOn() then return false end
  local seen = st.getNode(SEEN_NODE)
  if type(seen) ~= 'table' then seen = {} end
  local game = rawget(_G, 'g_game')
  local name = game and game.getCharacterName and game.getCharacterName() or nil
  if not H.firstOpen(seen, H.charKey(name), key) then return false end
  st.setNode(SEEN_NODE, seen)
  saveNow(st)
  return true
end

local function visible(w)
  local ok, v = pcall(function() return w:isVisible() end)
  return ok and v
end

-- the card opens a moment after the window, so it lands on top of it
-- the key is read when the window shows: a window of many pages changes it with the page (target.howKey)
local watched = {}
local function watch(target)
  local function check()
    local key = target.howKey
    -- howQuiet: the window opened by itself (the Daily Reward at login, O761): no card now, it stays due for the next opening
    if key and not target.howQuiet and alive(target) and visible(target) and firstOpen(key) then
      local later = rawget(_G, 'scheduleEvent')
      if later then later(function() show(key, target) end, 250) else show(key, target) end
    end
  end
  if not target.howWatched and rawget(_G, 'connect') then
    target.howWatched = true
    local cb = { onVisibilityChange = function(_, shown) if shown then check() end end }
    connect(target, cb)
    watched[#watched + 1] = { target = target, cb = cb }
  end
  -- the look at attach time waits one event: a window loaded visible and hidden by its module in the same call (the
  -- passive tree builds itself at login and hides at the end) was never opened by the player, so no card then (V34)
  local later = rawget(_G, 'scheduleEvent')
  if later then later(check, 0) else check() end
end

-- ---------------------------------------------------------------- the "?" buttons
local function makeButton(parent, card)
  local b = g_ui.createWidget('HowButton', parent)
  b:setText('?')
  b:setTooltip(tr('How it works: who it is for, what drops, what a death costs.'))
  local key = card.key
  b.onClick = function() show(key, parent) end
  return b
end

function attach(target, key, moduleName)
  if not alive(target) then return nil end
  local card = key and H.find(HowData, key) or H.forWindow(HowData, moduleName)
  if not card then return nil end
  if alive(target.howButton) then target.howButton:destroy() end
  local b = makeButton(target, card)
  -- a kit window keeps its X (ChaosKitCloseButton, id closeX) in the top right socket: the ? stands left of it, on its
  -- line (the fixed corner margin put the ? against the X, UI tour: Rewards > Achievements). The X's own flag, not
  -- isVisible: a window attaches before it shows (Rewards selectPage, then show), and a hidden window hides its X, so
  -- the ? fell to the corner margin over the X's left edge (owner 2026-12-18, Collection Log)
  local closeX = target.getChildById and target:getChildById('closeX')
  local xShown = alive(closeX) and (closeX.isExplicitlyVisible and closeX:isExplicitlyVisible() or
    not closeX.isExplicitlyVisible and closeX:isVisible())
  if xShown then
    b:addAnchor(AnchorVerticalCenter, 'closeX', AnchorVerticalCenter)
    b:addAnchor(AnchorRight, 'closeX', AnchorLeft)
    b:setMarginRight(H.CLOSE_GAP)
    target.howButton = b
    target.howKey = card.key
    watch(target)
    return b
  end
  b:addAnchor(AnchorTop, 'parent', AnchorTop)
  b:addAnchor(AnchorRight, 'parent', AnchorRight)
  -- the title bar corner of the window, not of its content: the anchor uses the padding rect (HowCore.buttonMargins)
  local function pad(fn)
    local ok, v = pcall(function() return target[fn](target) end)
    return ok and v or 0
  end
  local top, right = H.buttonMargins(pad('getPaddingTop'), pad('getPaddingRight'))
  b:setMarginTop(top)
  b:setMarginRight(right)
  target.howButton = b
  target.howKey = card.key
  watch(target)
  return b
end

function detach(target)
  if not alive(target) then return end
  if alive(target.howButton) then target.howButton:destroy() end
  target.howButton = nil
  target.howKey = nil
end

-- a goal row's ?: left of the row's go button on its line when the row shows one (the reward line ran under a ? at the
-- bottom right, UI tour: Next Goals), else the bottom right corner
function attachGoal(row, goalKey)
  local card = H.forGoal(HowData, goalKey)
  if not card or not alive(row) then return nil end
  local b = makeButton(row, card)
  local go = row.getChildById and row:getChildById('goButton')
  if alive(go) and go:isVisible() then
    b:addAnchor(AnchorVerticalCenter, 'goButton', AnchorVerticalCenter)
    b:addAnchor(AnchorRight, 'goButton', AnchorLeft)
    b:setMarginRight(H.CLOSE_GAP)
    return b
  end
  b:addAnchor(AnchorBottom, 'parent', AnchorBottom)
  b:addAnchor(AnchorRight, 'parent', AnchorRight)
  b:setMarginBottom(5)
  b:setMarginRight(6)
  return b
end

-- ---------------------------------------------------------------- the Help page (batch 13)
local function host()
  local m = rawget(_G, 'modules') and modules.game_helpsearch
  if m and m.helpPage then return m end
  return nil
end

local function drawPage(key)
  if not alive(page) then return end
  local feats = type(HowData) == 'table' and HowData.features or {}
  local card = key and H.find(HowData, key) or feats[1]
  if not card then return end
  pageKey = card.key
  local topics = page:getChildById('topics')
  for _, row in ipairs(topics and topics:getChildren() or {}) do row:setChecked(row.howKey == pageKey) end
  page:getChildById('cardTitle'):setText(H.title(card, lang(), convert))
  local list = page:getChildById('cardList')
  list:destroyChildren()
  LABELS = headings()
  for _, r in ipairs(H.rows(card, lang(), convert)) do
    local head = g_ui.createWidget('HowRowHead', list)
    head:setText(LABELS[r.id] or r.id)
    local text = g_ui.createWidget('HowRowText', list)
    text:setText(r.text)
  end
  local auto = page:getChildById('pageAuto')
  if auto then auto:setChecked(autoOn()) end
end

-- the topics follow the language: made again each time the page shows
local function buildTopics()
  if not alive(page) then return end
  local topics = page:getChildById('topics')
  topics:destroyChildren()
  local feats = type(HowData) == 'table' and HowData.features or {}
  for _, card in ipairs(feats) do
    local row = g_ui.createWidget('HowTopic', topics)
    row:setText(H.title(card, lang(), convert))
    row.howKey = card.key
    local key = card.key
    row.onClick = function() pcall(drawPage, key) end
  end
end

function openAll(key)
  local h = host()
  if not h or not alive(page) then return false end
  hide()
  pageKey = key or lastKey or pageKey
  if h.isHelpOpen('how') then pcall(drawPage, pageKey) else h.openHelp('how') end
  return true
end

local function buildPage()
  local h = host()
  local parent = h and h.helpPage('how')
  if not parent then return end
  page = g_ui.createWidget('HowPage', parent)
  local auto = page:getChildById('pageAuto')
  if auto then
    auto.onCheckChange = function(_, checked)
      setAuto(checked)
      local box = alive(window) and window:getChildById('autoBox')
      if box and box:isChecked() ~= checked then box:setChecked(checked) end
    end
  end
  pageHooks = { onShow = function()
    buildTopics()
    drawPage(pageKey)
  end }
  h.registerPage('how', pageHooks)
end

-- ---------------------------------------------------------------- module
function init()
  local ok, ui = pcall(g_ui.displayUI, 'howitworks')
  if ok and ui then
    window = ui
    -- client_chaos_uifade: the card shows whole at once, never half faded (it was see-through over the passive tree)
    window.chaosNoFade = true
    window:hide()
    local box = window:getChildById('autoBox')
    if box then
      box:setChecked(autoOn())
      box.onCheckChange = function(_, checked) setAuto(checked) end
    end
    -- the How it works page of the Help window (its style came with the file)
    local okPage, err = pcall(buildPage)
    if not okPage then g_logger.warning('[howitworks] page not made: ' .. tostring(err)) end
  else
    g_logger.warning('[howitworks] window not loaded: ' .. tostring(ui))
  end
  if rawget(_G, 'connect') and rawget(_G, 'g_game') then
    connect(g_game, { onGameEnd = hide })
  end
end

function terminate()
  if rawget(_G, 'disconnect') and rawget(_G, 'g_game') then
    pcall(disconnect, g_game, { onGameEnd = hide })
  end
  for _, entry in ipairs(watched) do
    if rawget(_G, 'disconnect') then pcall(disconnect, entry.target, entry.cb) end
    entry.target.howWatched = nil
  end
  watched = {}
  local h = host()
  if h and pageHooks then h.unregisterPage('how', pageHooks) end
  if alive(page) then page:destroy() end
  page, pageHooks = nil, nil
  if alive(window) then window:destroy() end
  window = nil
end
