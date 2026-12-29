-- Cinders of Chaos character select (client/MANIFEST.md "Character select").
--
-- The stock character list (client_entergame/characterlist.lua) stays loaded and keeps every function: the login
-- queue, the error boxes, auto reconnect, the sort and pins, the account status, Cancel, logging a character in. This
-- module only changes what the player sees and touches while the list is open before the game:
--   * the stock window is hidden; a full-screen screen shows instead, over the login scene (client_background with
--     client_chaos_login's living scene: the same background as the login screen);
--   * one card per character, in the stock list's order (pins and sort kept): class badge, name, class and ascension,
--     level, world, last login, season tag; click selects, double-click plays, the arrow keys / Home / End / Page keys
--     choose, Enter plays, Escape goes back. The stock list's focus follows the cards, so CharacterList.doLogin()
--     logs in the chosen character exactly as before;
--   * the chosen character large (3 to 4 times) with its real outfit: look type, colours and addons from the login
--     server's list (base patch 0025), wings, aura and shader from the website (accountapi.lua); it walks in place for
--     a moment when chosen, then idles; a click on it turns it;
--   * the footer: account status, "Show hidden characters" (always on, as in the stock window), "Record session",
--     auto reconnect, Create character (charcreate.lua), Back (the stock Cancel) and Play.
-- In the game (the list opened to switch characters) the stock window shows as before.

CharSelect = {}
local Core = CharSelectCore
local Api = ChaosAccountApi

local screen, stage, preview, pedestal, area   -- pedestal: the platform widget (platform.png)
local cards = {}           -- { widget, model, row (the stock list's row) }
local selected = 0
local orig = {}
local walkEvent
local direction = 2        -- Otc South
local CLOCKWISE = { [2] = 3, [3] = 0, [0] = 1, [1] = 2 }

local function alive(w)
  return w ~= nil and not w:isDestroyed()
end

local function theme()
  return modules.client_chaos_theme and modules.client_chaos_theme.ChaosTheme
end

local function stockWindow()
  local w = g_ui.getRootWidget():getChildById('charactersWindow')
  return alive(w) and w or nil
end

local function stockList()
  local w = stockWindow()
  return w and w:getChildById('characters') or nil
end

-- the new screen is for the list before the game; in the game (switching characters) the stock window stays
local function wanted()
  return not g_game.isOnline() and g_settings.getString('chaosCharSelect') ~= 'stock'
end

local function place(w, x, y, wd, ht)
  w:breakAnchors()
  w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  w:addAnchor(AnchorTop, 'parent', AnchorTop)
  w:setMarginLeft(math.floor(x))
  w:setMarginTop(math.floor(y))
  if wd then w:setSize({ width = math.floor(wd), height = math.floor(ht) }) end
end

local function characterByName(name)
  for _, c in ipairs(G.characters or {}) do
    if c.name == name then return c end
  end
end

local function worldFallback()
  local allowed = Core.allowedWorlds(Servers)
  return (G and type(G.server) == 'string' and G.server ~= '' and G.server) or allowed[1] or 'Cinders of Chaos'
end

-- ---------------------------------------------------------------- the big character
local function stopWalk()
  if walkEvent then removeEvent(walkEvent) end
  walkEvent = nil
end

local function idle()
  stopWalk()
  if alive(preview) then
    preview:setAnimate(false)
    preview:setIdleAnimate(true)
  end
end

local function walk(ms)
  stopWalk()
  if not alive(preview) then return end
  preview:setIdleAnimate(false)
  preview:setAnimate(true)
  walkEvent = scheduleEvent(idle, ms or 2400)
end

-- the client's size and displacement of a creature thing (for a look outfit_anchors.lua does not know)
local function thingInfo(id)
  -- before the dat loads the engine has only its null type (logged as an invalid client id, O782)
  local okd, loaded = pcall(function() return not g_things.isDatLoaded or g_things.isDatLoaded() end)
  if okd and loaded == false then return nil end
  local ok, t = pcall(function() return g_things.getThingType(id, ThingCategoryCreature) end)
  if not ok or not t then return nil end
  local function get(m) local okm, v = pcall(t[m], t) return okm and v or nil end
  return { w = get('getWidth'), h = get('getHeight'), dx = get('getDisplacementX'), dy = get('getDisplacementY') }
end

-- the lift of a winged character (Outfit::draw with the feature GameWingOffset)
local function wingLift()
  local ok, on = pcall(function() return GameWingOffset and g_game.getFeature(GameWingOffset) end)
  return (ok and on) and 6 or 0
end

-- the x shift base patch 0193 gives the wings of an outfit (centred on the body); 0 without it
local function wingShift(outfit)
  local m = modules.client_chaos_wingfit
  if not (m and m.WingFit) or not outfit or (tonumber(outfit.wings) or 0) <= 0 then return 0 end
  local ok, s = pcall(m.WingFit.shift, outfit, wingLift())
  return ok and tonumber(s) or 0
end

local TOP_ROOM = 56        -- px kept free at the top of the stage (the top menu's System button)
local BELOW_TEXT = 100     -- px under the platform for the name, class and info lines and the hint (on its plate)
-- a phone: the lines use the larger $mobile fonts, so the hint plate covered the info line (UI audit 2026-12-16)
local BELOW_TEXT_MOBILE = 120

local function belowText()
  local ok, m = pcall(function() return g_app.isMobile() end)
  return (ok and m == true) and BELOW_TEXT_MOBILE or BELOW_TEXT
end
local heroFigure           -- CharSelectCore.figure of the shown outfit

-- the shown character on the dais: its body's centre on the dais centre, its ground row on the top face (a flying one
-- hovering over it, its shadow under it; outfit_anchors.lua), 4x when the whole picture (wings and aura too) fits
-- under the top menu, else 3x, else 3x lower; the dais as wide as the body needs (CharSelectCore.platformFor)
local function relayout()
  if not alive(stage) then return end
  local W, H = stage:getWidth(), stage:getHeight()
  if W < 50 or H < 50 then return end
  local cx = math.floor(W / 2)
  local fig = heroFigure or Core.figure(CharSelectAnchors, { type = 128 })
  local plat = Core.platformFor(fig)
  -- the dais is seen from above, so it reaches as far below its centre as above it: room for it at 4x
  local belowRoom = belowText() + Core.platformBelow(128, plat)
  local feet = math.floor(math.min(H * 0.64, H - belowRoom))
  local T, _, drop = Core.fitPreview(fig, { above = feet - TOP_ROOM, half = cx - 8,
    below = math.max(0, H - belowRoom - feet) })
  feet = feet + drop
  local x, y, size = Core.placeRect(fig, T, cx, feet)
  place(preview, x, y, size, size)
  pedestal:setImageSource(Core.ICON_DIR .. plat.image)
  place(pedestal, Core.platformRect(T, cx, feet, plat))
  local shadow = stage:getChildById('hoverShadow')
  shadow:setVisible(pedestal:isVisible() and (fig.hover or 0) > 0)
  place(shadow, Core.shadowRect(T, cx, feet))
  local name = stage:getChildById('heroName')
  name:breakAnchors()
  name:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
  name:addAnchor(AnchorTop, 'parent', AnchorTop)
  name:setMarginTop(feet + Core.platformBelow(T, plat) + 2)
end

local function showHero(m, animate)
  local name, cls, info = stage:getChildById('heroName'), stage:getChildById('heroClass'), stage:getChildById('heroInfo')
  if not m then
    heroFigure = nil
    preview:setVisible(false)
    pedestal:setVisible(false)
    stage:getChildById('hoverShadow'):setVisible(false)
    name:setText(tr('No character yet'))
    cls:setText(tr('Create one with the button below.'))
    info:setText('')
    return
  end
  pedestal:setVisible(true)
  preview:setVisible(m.outfit ~= nil)
  local drawn = Core.previewOutfit(CharSelectAnchors, m.outfit)  -- a tall aura left out (CharSelectCore.smallAura)
  heroFigure = Core.figure(CharSelectAnchors, drawn, thingInfo, wingLift(), wingShift(drawn))
  if drawn then
    preview:setOutfit(drawn)
    preview:setDirection(direction)
  end
  relayout()
  name:setText(m.name)
  cls:setText(m.classText .. (m.levelText ~= '' and (', ' .. m.levelText) or ''))
  local parts = { m.world }
  if m.season ~= '' then parts[#parts + 1] = m.season end
  if m.lastLogin ~= '' then parts[#parts + 1] = m.lastLogin end
  info:setText(table.concat(parts, '   '))
  if animate then walk() else idle() end
end

-- ---------------------------------------------------------------- the cards
-- O411: streamer mode (client_chaos_streamer) shows only the chosen character's name on the cards
local function shownName(name, chosen)
  local s = ChaosStreamer
  if s and s.listName then return s.listName(name, chosen) end
  return name
end

local function refreshCardNames()
  for j, c in ipairs(cards) do
    if alive(c.widget) and c.widget.name then c.widget.name:setText(shownName(c.model.name, j == selected)) end
  end
end

-- client_chaos_streamer calls this when streamer mode turns on or off
function CharSelect.refreshNames()
  if alive(screen) then refreshCardNames() end
end

function CharSelect.select(i, quiet)
  if not alive(screen) then return end
  if i < 1 or i > #cards then
    selected = 0
    showHero(nil)
    return
  end
  local changed = i ~= selected
  selected = i
  for j, c in ipairs(cards) do
    c.widget:setChecked(j == i)
    if c.widget.selEdge then c.widget.selEdge:setVisible(j == i) end
  end
  refreshCardNames()
  local c = cards[i]
  area:ensureChildVisible(c.widget)
  local list = stockList()
  if list and alive(c.row) and list:getFocusedChild() ~= c.row then
    list:focusChild(c.row, KeyboardFocusReason)
  end
  if changed or quiet then showHero(c.model, changed and not quiet) end
end

local function rebuild()
  if not alive(screen) then return end
  local list = stockList()
  local rows, chars = {}, {}
  for _, row in ipairs(list and list:getChildren() or {}) do
    local ch = characterByName(row.characterName)
    if ch then
      rows[#rows + 1] = row
      chars[#chars + 1] = ch
    end
  end
  local st = Api.state()
  local models = Core.cards(chars, st and st.looks, os.time(), { allowed = Core.allowedWorlds(Servers), fallback = worldFallback() })
  area:destroyChildren()
  cards = {}
  local th = theme()
  for i, m in ipairs(models) do
    local w = g_ui.createWidget('ChaosCharCard', area)
    w.icon:setImageSource(m.icon)
    w.name:setText(shownName(m.name, false))
    if th and th.applyFont then th.applyFont(w.name, 'heading') end
    w.line:setText(m.classText .. (m.levelText ~= '' and (', ' .. m.levelText) or ''))
    w.sub:setText(m.world .. (m.lastShort ~= '' and (', ' .. m.lastShort) or ''))
    w.season:setText(m.season)
    w.onClick = function() CharSelect.select(i) return true end
    w.onDoubleClick = function()
      CharSelect.select(i)
      CharSelect.play()
      return true
    end
    cards[i] = { widget = w, model = m, row = rows[i] }
  end
  local count = screen:recursiveGetChildById('count')
  count:setText(Core.slotsText(#cards, st and st.account and st.account.slots))
  -- the empty state of the list (UI revamp batch 14): no character on the account yet
  for _, id in ipairs({ 'emptyIcon', 'emptyTitle', 'emptyHint' }) do
    local e = screen:recursiveGetChildById(id)
    if e then e:setVisible(#cards == 0) end
  end
  local focused = list and list:getFocusedChild()
  local index = #cards > 0 and 1 or 0
  for i, c in ipairs(cards) do
    if c.row == focused then index = i end
  end
  selected = 0
  CharSelect.select(index, true)
end

local function pageSize()
  return math.max(1, math.floor(area:getHeight() / 66))
end

-- the card of a character by name (the cards stand in the stock list's order, not the login server's); false when it is not there.
-- Another module reaches this as modules.client_chaos_charselect.CharSelect: this module is sandboxed, so CharSelect is not in _G
function CharSelect.choose(name)
  for i, c in ipairs(cards) do
    if c.model.name == name then
      CharSelect.select(i, true)
      return true
    end
  end
  return false
end

function CharSelect.play()
  if selected < 1 or not cards[selected] then return end
  local list, row = stockList(), cards[selected].row
  if list and alive(row) then list:focusChild(row, KeyboardFocusReason) end
  CharacterList.doLogin()
end

function CharSelect.back()
  if CharCreate.isOpen() then
    CharCreate.close()
    return
  end
  CharacterList.hide(true)
end

-- ---------------------------------------------------------------- the footer
local function updateFooter()
  if not alive(screen) then return end
  local footer = screen:getChildById('footer')
  local account = G.characterAccount or {}
  local win = stockWindow()
  local stockLabel = win and win:getChildById('accountStatusLabel')
  footer.accountStatus:setText(stockLabel and stockLabel:getText() or '')
  footer.accountStatus:setOn(stockLabel and stockLabel:isOn() or false)
  local free = SubscriptionStatus and account.subStatus == SubscriptionStatus.Free and (tonumber(account.premDays) or 0) < 1
  footer.accountIcon:setImageSource(free and '/images/game/entergame/nopremium' or '/images/game/entergame/premium')
  footer.recordBox:setChecked(g_settings.getBoolean('recordSession', false))
  footer.autoReconnect:setText(tr(g_settings.getBoolean('autoReconnect', false) and 'Auto reconnect: On' or 'Auto reconnect: Off'))
  -- as wide as its translated text needs ("Reconex\227o autom\225tica: Desligado" is longer than the English)
  footer.autoReconnect:setWidth(math.max(150, footer.autoReconnect:getTextSize().width + 24))
  if footer.languageButton then
    footer.languageButton:setVisible(ChaosLocale ~= nil)
    if ChaosLocale then footer.languageButton:setText(ChaosLocale.buttonText()) end
  end
  local create = footer.createButton
  if Api.enabled() then
    create:setEnabled(true)
    create:setTooltip(tr('Create a new character on this account'))
  else
    create:setEnabled(false)
    create:setTooltip(tr('Character creation in the client is not set up: create characters on the website.'))
  end
end

local function loadLooks()
  updateFooter()
  if not Api.enabled() then return end
  Api.refresh(function(st, err)
    if not alive(screen) or not screen:isVisible() then return end
    if st then
      local keep = selected
      rebuild()
      if keep > 0 and keep <= #cards then CharSelect.select(keep, true) end
    else
      g_logger.info('[charselect] website looks: ' .. tostring(err))
    end
  end)
end

-- ---------------------------------------------------------------- the screen
local function ensureScreen()
  if alive(screen) then return end
  screen = g_ui.createWidget('ChaosCharSelectScreen', g_ui.getRootWidget())
  stage = screen:getChildById('stage')
  preview = stage:getChildById('preview')
  pedestal = stage:getChildById('pedestal')
  area = screen:recursiveGetChildById('cards')
  local th = theme()
  if th and th.applyFont then
    th.applyFont(screen:recursiveGetChildById('title'), 'subtitle')
    th.applyFont(stage:getChildById('heroName'), 'display')
    th.applyFont(stage:getChildById('heroClass'), 'heading')
  end
  preview.onClick = function()
    direction = CLOCKWISE[direction] or 2
    preview:setDirection(direction)
    walk(1200)
    return true
  end
  local footer = screen:getChildById('footer')
  footer.playButton.onClick = CharSelect.play
  footer.cancelButton.onClick = CharSelect.back
  footer.createButton.onClick = function() CharCreate.open() end
  footer.autoReconnect.onClick = function()
    CharacterList.toggleAutoReconnect()
    updateFooter()
  end
  footer.recordBox.onCheckChange = function(_, checked) g_settings.set('recordSession', checked) end
  if footer.languageButton then
    footer.languageButton.onClick = function(w) if ChaosLocale then ChaosLocale.showMenu(w) end end
  end
  for _, key in ipairs({ 'Up', 'Down', 'Left', 'Right', 'Home', 'End', 'PageUp', 'PageDown' }) do
    g_keyboard.bindKeyPress(key, function()
      if CharCreate.isOpen() then return end
      CharSelect.select(Core.move(selected, #cards, key, pageSize()))
    end, screen)
  end
  g_keyboard.bindKeyDown('Enter', function() if not CharCreate.isOpen() then CharSelect.play() end end, screen)
  g_keyboard.bindKeyDown('Escape', CharSelect.back, screen)
  connect(stage, { onGeometryChange = relayout })
end

function CharSelect.restoreFocus()
  if alive(screen) and screen:isVisible() then
    g_client.setInputLockWidget(screen)
    screen:focus()
  end
end

function CharSelect.isVisible()
  return alive(screen) and screen:isVisible()
end

-- the login screen's logo (client_chaos_login: chaosLogo with its glow, chaosSparks) would stand behind the character;
-- it is hidden while the select shows and comes back with the login screen,
-- and its server status line (top left, "Server online" / "Connecting..." while the status service has not answered)
-- (login.lua sets the status dot's visibility itself every few seconds, so those two are hidden by opacity)
local LOGO_IDS = { 'chaosLogo', 'chaosSparks' }
local STATUS_IDS = { 'chaosStatus', 'chaosStatusDot' }
local function setLogoHidden(hidden)
  local bg = modules.client_background and modules.client_background.getBackground and modules.client_background.getBackground()
  if not alive(bg) then return end
  for _, id in ipairs(LOGO_IDS) do
    local w = bg:getChildById(id)
    if alive(w) then w:setVisible(not hidden) end
  end
  for _, id in ipairs(STATUS_IDS) do
    local w = bg:getChildById(id)
    if alive(w) then w:setOpacity(hidden and 0 or 1) end
  end
end

local noteTicket
local function onShow()
  noteTicket()
  -- a login that went past the login screen's "press any key" (a launcher, a script) leaves its splash line waiting
  local cl = modules.client_chaos_login and modules.client_chaos_login.ChaosLogin
  if cl and cl.endSplash then pcall(cl.endSplash) end
  local win = stockWindow()
  if not win or not win:isVisible() or not wanted() then
    if alive(screen) then screen:hide() end
    return
  end
  ensureScreen()
  setLogoHidden(true)
  -- the living scene's map name stood over the character column (UI audit 2026-12-16): hidden while the list shows
  local scene = modules.client_chaos_login and modules.client_chaos_login.LoginScene
  if scene and scene.setCaptionVisible then pcall(scene.setCaptionVisible, false) end
  win:hide()
  screen:show()
  screen:raise()
  screen:focus()
  g_client.setInputLockWidget(screen)
  relayout()
  rebuild()
  loadLooks()
end

local function onHide(showLogin)
  CharCreate.close()
  stopWalk()
  if alive(screen) then screen:hide() end
  setLogoHidden(false)
  local scene = modules.client_chaos_login and modules.client_chaos_login.LoginScene
  if scene and scene.setCaptionVisible then pcall(scene.setCaptionVisible, true) end
  if showLogin then Api.reset() end
end

-- ---------------------------------------------------------------- a login with Google or Discord (O903)
-- its password is a token the account login takes once (server src-patch 0099). The game takes the same token while the
-- character plays and for 30 minutes after it leaves (or after the character list), for 12 hours in all: WINDOW and MOST of
-- the server's data/scripts/chaos/social_login.lua (O1169). Past that, the player signs in once more.
local SOCIAL_MARK = 'chaos-sso1:'
local SOCIAL_WINDOW = 1800 - 30
local SOCIAL_MOST = 12 * 3600 - 120
local ticket, ticketAt  -- the token in use, the time of its list, last game entry or last end of the game
local ticketFrom        -- the time of its sign-in
local leavingAt         -- the game is being left to sign in again

local function socialPassword()
  local p = G and G.password
  return type(p) == 'string' and p:sub(1, #SOCIAL_MARK) == SOCIAL_MARK and p or nil
end

local function signInAgain(note)
  CharacterList.hide(true)
  local m = modules.client_chaos_sociallogin
  local social = m and m.ChaosSocialLogin
  if not (social and social.again and social.again(note)) then
    displayInfoBox(tr('Login with Google or Discord'), note)
  end
end

local function windowEnded()
  signInAgain(tr('Your login with Google or Discord has ended. Sign in once more to enter the game.'))
end

function noteTicket(moved)
  local p, now = socialPassword(), os.time()
  if p ~= ticket then ticket, ticketFrom, ticketAt = p, now, now elseif moved then ticketAt = now end
end

local function onGameStart()
  leavingAt = nil
  noteTicket(true)
end

local function onGameEnd()
  local at = leavingAt
  leavingAt = nil
  noteTicket(true)
  -- a moment later: the stock list opens at the end of the game too
  if at and os.time() - at <= 40 then scheduleEvent(windowEnded, 100) end
end

-- true when the token would be refused: no game login is sent, the provider login starts again
local function ticketPassed()
  local p = socialPassword()
  if not p or p ~= ticket then return false end
  local now = os.time()
  if now - ticketFrom < SOCIAL_MOST and (g_game.isOnline() or now - ticketAt < SOCIAL_WINDOW) then return false end
  if g_game.isOnline() then
    leavingAt = os.time()
    g_game.safeLogout()
  else
    windowEnded()
  end
  return true
end

-- after a creation: read the character list again from the login server, the new character chosen
function CharSelect.afterCreate(name)
  if type(name) == 'string' and name ~= '' then
    g_settings.set('last-used-character', name)
    local first = G.characters and G.characters[1]
    if first and first.worldName then g_settings.set('last-used-world', first.worldName) end
  end
  if socialPassword() then
    signInAgain(tr('%s was created. Sign in once more to see the new character.', tostring(name or '?')))
    return
  end
  CharacterList.hide()
  EnterGame.doLogin(G.account, G.password, G.authenticatorToken, nil, G.gtoken)
end

-- ---------------------------------------------------------------- module
function init()
  if not CharacterList or not CharacterList.show then
    g_logger.warning('[charselect] the stock character list is not loaded: keeping it as it is')
    return
  end
  g_ui.importStyle('charselect')
  for _, k in ipairs({ 'create', 'show', 'hide', 'isVisible', 'destroy', 'rebuildCharactersList', 'doLogin' }) do
    orig[k] = CharacterList[k]
  end
  CharacterList.show = function(...)
    local r = orig.show(...)
    onShow()
    return r
  end
  CharacterList.hide = function(showLogin, ...)
    onHide(showLogin)
    return orig.hide(showLogin, ...)
  end
  CharacterList.isVisible = function(...)
    return orig.isVisible(...) or CharSelect.isVisible()
  end
  CharacterList.doLogin = function(...)
    if ticketPassed() then return end
    return orig.doLogin(...)
  end
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  CharacterList.destroy = function(...)
    onHide(true)
    return orig.destroy(...)
  end
  CharacterList.rebuildCharactersList = function(...)
    local r = orig.rebuildCharactersList(...)
    if CharSelect.isVisible() then rebuild() end
    return r
  end
  -- the list is already open (the module was reloaded)
  if stockWindow() and stockWindow():isVisible() then onShow() end
end

function terminate()
  if CharacterList then
    for k, fn in pairs(orig) do CharacterList[k] = fn end
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  end
  orig = {}
  CharCreate.close()
  stopWalk()
  local win = stockWindow()
  local wasShown = CharSelect.isVisible()
  if alive(screen) then screen:destroy() end
  setLogoHidden(false)
  screen, stage, preview, pedestal, area = nil, nil, nil, nil, nil
  cards, selected = {}, 0
  if wasShown and win then
    win:show()
    g_client.setInputLockWidget(win)
  end
end
