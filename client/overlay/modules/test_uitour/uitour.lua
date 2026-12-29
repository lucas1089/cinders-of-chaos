-- uitour.lua: TEST ONLY, the window tour of tools/ci/ui_tour.sh (UI revamp, client/MANIFEST.md "UI tour (UI revamp)").
-- Armed only by the environment variable CHAOS_UITOUR=1 (uitourlogic.lua parseEnv): then, for every view (window size) of
-- CHAOS_UITOUR_VIEWS, it writes a still line on the login screen, signs in with CHAOS_LIVE_ACCOUNT / CHAOS_LIVE_PASSWORD,
-- writes one on the character list, enters with CHAOS_LIVE_CHARACTER, writes one of the HUD, then runs every entry of the hub
-- menu (uitourlogic.lua plan: the cards of ChaosTopBarTree, the Store) one at a time through ChaosTopBar.runRaw (the window
-- itself, never the side dock): it waits until a window shows (the visible widgets before and after), gives it time to draw,
-- writes "uitour: still VIEW/NAME WxH ..." (the script grabs that rectangle of the screen), holds it, runs the entry again to
-- close it and hides what is left. An executed entry that shows nothing fails the run. At the end "uitour: done ok" and the
-- client exits. Without the variable init() returns at once: no window, no hotkey, no hub card. The password is never logged.
ChaosUiTour = {}
local T = ChaosUiTour
local L = ChaosUiTourLogic

local cfg
local events = {}
local finished = false
local stills, skips = 0, 0

local function log(text)
  g_logger.info('uitour: ' .. text)
end

local function later(ms, fn)
  events[#events + 1] = scheduleEvent(function()
    if finished then return end
    local ok, err = pcall(fn)
    if not ok then
      log('fail error ' .. tostring(err))
      T.finish('error')
    end
  end, ms)
end

local function waitFor(cond, ms, yes, no)
  local start = g_clock.millis()
  local function poll()
    local ok, v = pcall(cond)
    if ok and v then return yes(v) end
    if g_clock.millis() - start >= ms then return no() end
    later(L.POLL_MS, poll)
  end
  poll()
end

local function me()
  return g_game.isOnline() and g_game.getLocalPlayer() or nil
end

function T.finish(how)
  if finished then return end
  finished = true
  log(('done %s (%d stills, %d skipped)'):format(tostring(how), stills, skips))
  scheduleEvent(function() g_app.exit() end, 1500)
end

-- the visible widgets with an id, to L.MAX_DEPTH: {path -> {id, width, height, parent = parent path, widget}}
local function snapshot()
  local out = {}
  local function walk(w, path, depth)
    for i, c in ipairs(w:getChildren()) do
      if c:isVisible() then
        local id = c:getId()
        if not id or id == '' then id = '#' .. i end
        local key = path .. '/' .. id
        if out[key] then key = key .. '#' .. i end
        out[key] = {id = id, width = c:getWidth(), height = c:getHeight(), parent = path, widget = c}
        if depth < L.MAX_DEPTH then walk(c, key, depth + 1) end
      end
    end
  end
  out.root = {id = 'root', width = rootWidget:getWidth(), height = rootWidget:getHeight()}
  walk(rootWidget, 'root', 1)
  return out
end

local function hideById(id)
  local w = rootWidget:recursiveGetChildById(id)
  if w and w:isVisible() then pcall(w.hide, w) return true end
  return false
end

-- the How it works card shows the first time a window opens: never in a picture
local function hideCards()
  hideById('howWindow')
end

-- the windows a login opens by themselves (patch notes, daily reward, a welcome) would cover the HUD
local function closeStrayWindows()
  for _, w in ipairs(rootWidget:getChildren()) do
    if w:isVisible() and w.getClassName and w:getClassName() == 'UIWindow' then
      log('window left open, closed: ' .. tostring(w:getId()))
      pcall(w.hide, w)
    end
  end
  hideCards()
end

-- client_chaos_topbar is sandboxed: its globals live in its module table (as game_chaosdock reads them)
local function topbarGlobal(name)
  local m = modules and modules.client_chaos_topbar
  return (type(m) == 'table' and rawget(m, name)) or rawget(_G, name)
end

local function topBar()
  return topbarGlobal('ChaosTopBar')
end

local function treeHubs()
  local tree = topbarGlobal('ChaosTopBarTree')
  return type(tree) == 'table' and tree.HUBS or {}
end

local function resize(view, nextFn)
  pcall(function() g_window.move({x = 0, y = 0}) end)
  pcall(function() g_window.resize({width = view.width, height = view.height}) end)
  later(L.RESIZE_MS, function()
    local ok, w, h = pcall(function() return g_window.getWidth(), g_window.getHeight() end)
    if ok then
      log(('view %s: window %dx%d'):format(view.id, w, h))
      if w ~= view.width or h ~= view.height then log('view ' .. view.id .. ': the window did not take the size') end
    end
    nextFn()
  end)
end

local function still(view, name, extra)
  hideCards()
  stills = stills + 1
  log(L.stillLine(view, name, extra))
  -- the passive tree builds its widgets over frames: what was built when the picture was taken (UI tour 2026-12-10, fifth
  -- review: the first desktop picture showed an empty canvas)
  if name == 'game_passivetree' then
    local m = modules and modules.game_passivetree
    local ok, st = pcall(function() return m.getTreeStats() end)
    if ok and type(st) == 'table' then log(L.treeLine(view, st)) end
  end
end

-- each view in turn: fn(view, done) for every view of cfg, then after()
local function eachView(fn, after)
  local i = 0
  local function step()
    i = i + 1
    local view = cfg.views[i]
    if not view then return after() end
    resize(view, function() fn(view, function() later(L.GAP_MS, step) end) end)
  end
  step()
end

local function holdStill(view, name, extra, done)
  later(L.DRAW_MS, function()
    still(view, name, extra)
    later(L.HOLD_MS, done)
  end)
end

local function wanted(name)
  return not cfg.only or cfg.only[name]
end

local function ids(keys, set)
  local out = {}
  for _, k in ipairs(keys) do out[#out + 1] = tostring(set[k].id) end
  return table.concat(out, ',')
end

-- one entry: open, still, close. The raw entry first (the window itself); when it shows nothing (a window of the side dock's
-- tabs or of the right column, which the dock hides while it is on), once more through the menu's own route
-- (ChaosTopBar.run: the dock opens on the tab, or lifts the window out of the column), as a player's press does
local function tourEntry(view, item, done, viaMenu)
  local bar = topBar()
  if not me() then
    log('fail out of the game')
    return T.finish('left the game')
  end
  local run = viaMenu and bar.run or bar.runRaw
  local function nothing(why)
    if not viaMenu and bar.run then
      log(('%s/%s: "%s" %s, again through the menu route'):format(view.id, item.name, item.text, why))
      return later(L.CLOSE_MS, function() tourEntry(view, item, done, true) end)
    end
    log(('fail window %s/%s: "%s" %s'):format(view.id, item.name, item.text, why))
    later(L.GAP_MS, done)
  end
  hideCards()
  local before = snapshot()
  local ok, ran = pcall(run, item.text)
  if not ok then return nothing('raised an error: ' .. tostring(ran)) end
  if not ran then
    skips = skips + 1
    log(('skip %s/%s: "%s" is not in the menu (no entry)'):format(view.id, item.name, item.text))
    return later(L.GAP_MS, done)
  end
  local how = viaMenu and 'menu' or 'entry'
  waitFor(function()
    local d = L.entryDiff(item.text, before, snapshot())
    if #d.added > 0 or #d.removed > 0 then return d end
    return false
  end, L.OPEN_WAIT_MS, function()
    -- give a list a moment to fill, then read the change again (the window may have brought more with it)
    later(L.DRAW_MS, function()
      local now = snapshot()
      local d = L.entryDiff(item.text, before, now)
      if #d.added > 0 then
        still(view, item.name, ('%s "%s" shows %s'):format(how, item.text, ids(d.added, now)))
        for _, k in ipairs(d.added) do
          local w = now[k].widget
          local ok, tried = pcall(function() return w and w.chaosFitTried end)
          local line = ok and L.fitLine(view, item.name, now[k].id, tried)
          if line then log(line) end
        end
        later(L.HOLD_MS, function()
          pcall(run, item.text)
          later(L.CLOSE_MS, function()
            for _, k in ipairs(d.added) do
              local w = now[k].widget
              if w and w:isVisible() then
                log('hidden after the close: ' .. tostring(now[k].id))
                pcall(w.hide, w)
              end
            end
            later(L.GAP_MS, done)
          end)
        end)
      elseif #d.removed > 0 then
        -- the entry hid a window that was already shown (a toggle): show it again, take it, leave it as it was
        log(('%s/%s: "%s" hid %s, shown again'):format(view.id, item.name, item.text, ids(d.removed, before)))
        local restored, ranAgain = pcall(run, item.text)
        later(L.DRAW_MS, function()
          if item.text == 'Party' and not (restored and ranAgain and L.partyKey(snapshot())) then
            log('fail window ' .. view.id .. '/' .. item.name .. ': Party did not reopen')
            return later(L.GAP_MS, done)
          end
          still(view, item.name, ('%s "%s" kept open'):format(how, item.text))
          later(L.HOLD_MS + L.GAP_MS, done)
        end)
      else
        nothing('showed a window that went at once')
      end
    end)
  end, function()
    nothing(('showed no window in %d ms'):format(L.OPEN_WAIT_MS))
  end)
end

-- Explicit opt-in for the desktop panel review. Go through keyboard dispatch
-- and keep a diagnostic in the log if the game did not receive the key.
local function panelTour(view, done)
  closeStrayWindows()
  local panels = modules.game_cinderspanels
  local console = modules.game_console
  local wasChat = console.isChatEnabled()
  if ChaosLocale then ChaosLocale.set('pt-BR', true) end
  if wasChat then console.toggleChat() end
  modules.game_bagpanel.selectPage('main')
  local function key(k, code)
    local combo = panels.shortcut(k)
    if combo then
      local mod = combo == k and KeyboardNoModifier or KeyboardShiftModifier
      signalcall(rootWidget.onKeyDown, rootWidget, code, mod, k)
    end
    if not panels.isOpen(k) then
      log('panel shortcut failed: ' .. tostring(combo))
      panels.toggle(k)
    end
    return combo or 'menu'
  end
  local plan = {
    {'cinders_notice', function() end},
    {'cinders_next', function() modules.game_chaosnotify.closeNotification() end},
    {'cinders_character', function()
      modules.game_chaosnotify.hideAllNotifications()
      return key('C', KeyC)
    end},
    {'cinders_compare', function() return key('I', KeyI) end},
    {'cinders_inventory', function() panels.toggle('C') end},
    {'cinders_journal', function() panels.closeAll() topBar().run('Main Quest') end},
    {'cinders_options', function() modules.game_goals.hide() topBar().run('Options') end},
    {'cinders_atlas', function()
      modules.client_chaos_options.closeSettings()
      assert(topBar().run('Rift Atlas'), 'Adventure has no Rift Atlas entry')
    end},
    {'cinders_atlas_hud', function()
      local atlas = rootWidget:recursiveGetChildById('riftAtlasWindow')
      assert(atlas and atlas:isVisible(), 'Adventure did not open Rift Atlas')
      modules.game_riftatlas.hide()
      local hud = modules.game_interface.getMapPanel():recursiveGetChildById('riftHud')
      local button = hud and hud:recursiveGetChildById('atlasButton')
      assert(button and button.onClick, 'Rift HUD has no atlas button')
      -- The fixture is in town. Exercise the real button callback without
      -- claiming an active rift or a manual click during combat.
      signalcall(button.onClick, button)
      assert(atlas:isVisible(), 'Rift HUD did not reopen Rift Atlas')
      return 'Rift HUD callback'
    end},
  }
  if cfg.only and cfg.only.screen_hud then
    table.insert(plan, 3, {'screen_hud', function()
      modules.game_chaosnotify.hideAllNotifications()
      local root = modules.game_interface.getRootPanel()
      for _, id in ipairs({'gameLeftPanels', 'gameRightPanels'}) do
        local side = root:getChildById(id)
        for _, column in ipairs(side:getChildren()) do
          assert(not column:isVisible(), id .. ' has a visible sidebar')
        end
      end
      for _, id in ipairs({'chaosRightPanelToggle', 'gameLeftActionPanel', 'gameRightActionPanel',
                            'addLeftPanelButton', 'addRightPanelButton', 'removeLeftPanelButton', 'removeRightPanelButton'}) do
        local w = root:getChildById(id)
        assert(not w or not w:isVisible(), id .. ' still visible')
      end
      local bar = root:getChildById('chaosHotbar')
      assert(bar and bar:isVisible(), 'missing hotbar')
      local offset = bar:getX() - root:getX() + (bar:getWidth() - root:getWidth()) / 2
      assert(math.abs(offset) <= 0.5, 'hotbar off centre by ' .. offset)
      return 'no sidebars, hotbar offset ' .. offset
    end})
  end
  if cfg.only and cfg.only.orb_preview and cfg.only.screen_hud and view.id == 'desktop' then
    -- Change only the test widgets. No player events, damage, purchases or server writes.
    local saved = {}
    local function preview(id, fill)
      local w = modules.game_interface.getRootPanel():getChildById(id)
      local liquid, label = w:getChildById('liquid'), w:getChildById('value')
      assert(liquid:getUiShader() == 'chaos_ui_orb', 'missing liquid shader on ' .. id)
      local phase = liquid:getUiShaderParam(2)
      if not saved[id] then
        saved[id] = {liquid:getUiShaderParam(0), label:getText()}
      end
      liquid:setUiShaderParams(fill or saved[id][1], fill and 0.32 or 0, phase, 1)
      label:setText(fill and tostring(math.floor(fill * 100)) .. '%' or saved[id][2])
    end
    table.insert(plan, 4, {'orb_sample', function()
      preview('healthOrb', 0.68)
      preview('manaOrb', 0.35)
      return 'simulated widget fills'
    end})
    table.insert(plan, 5, {'orb_recovery', function()
      preview('healthOrb', 0.28)
      preview('manaOrb', 0.84)
      return 'simulated widget fills'
    end})
    table.insert(plan, 6, {'orb_restored', function()
      preview('healthOrb')
      preview('manaOrb')
    end})
  end
  if cfg.only and cfg.only.pouches_preview and view.id == 'desktop' then
    local bag, inventory = modules.game_bagpanel, nil
    local function clickPurse()
      local window = rootWidget:recursiveGetChildById('cindersInventory')
      assert(window and window:isVisible() and panels.isOpen('I'), 'inventory closed')
      inventory = inventory or window
      assert(window == inventory, 'inventory replaced')
      window:getChildById('inventoryPurse').onClick()
    end
    local at = 1
    while plan[at][1] ~= 'cinders_inventory' do at = at + 1 end
    table.insert(plan, at + 1, {'store_purse', clickPurse})
    for i, kind in ipairs({'orbs', 'keys', 'gems', 'runes', 'loot'}) do
      table.insert(plan, at + 1 + i, {'store_' .. kind, function()
        assert(panels.isOpen('I') and inventory:isVisible(), 'dock replaced inventory')
        local tab = inventory:getChildById('inventoryTab_' .. kind)
        assert(tab and tab:isVisible(), 'missing tab ' .. kind)
        assert(tab.onMouseRelease(tab, tab:getPosition(), MouseLeftButton), 'tab refused ' .. kind)
        return kind .. ' tab'
      end, function()
        local c = bag.currentBag()
        local id = tonumber(modules.game_pouches.getState().ids[kind])
        assert(c and c:getContainerItem():getId() == id, 'wrong selection for ' .. kind)
        assert(inventory:isVisible() and panels.isOpen('I'), 'lost inventory on ' .. kind)
        log('opened ' .. kind .. ' id ' .. id .. ' items ' .. c:getItemsCount())
      end})
    end
    table.insert(plan, at + 7, {'store_return', clickPurse})
  end
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then
      modules.game_riftatlas.hide()
      if wasChat then console.toggleChat() end
      return done()
    end
    local how = shot[2]()
    holdStill(view, shot[1], how or 'desktop', function()
      if shot[3] then shot[3]() end
      step()
    end)
  end
  later(1300, step)
end

-- Explicit opt-in (number_font, O1204): Settings > Interface at the number font, a picture per choice of its combo box. The
-- player's own choice comes back at the end.
local function numberFontTour(view, done)
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  modules.client_chaos_options.openSettings('interface')
  later(1300, function()
    local body = rootWidget:recursiveGetChildById('pageInterface'):getChildById('body')
    local preview, combo
    local function find(w)
      for _, c in ipairs(w:getChildren()) do
        if c:getStyleName() == 'SetNumberPreview' then preview = c return end
        find(c)
      end
    end
    find(body)
    assert(preview, 'Settings shows no number font preview')
    for _, row in ipairs(preview:getParent():getChildren()) do
      if row:getStyleName() == 'SetComboRow' then combo = row.control end
    end
    local saved = combo.currentIndex
    body:ensureChildVisible(preview:getParent())
    local i, last = 0, nil
    local function step()
      i = i + 1
      if i > #combo.options then
        combo:setCurrentIndex(saved)
        modules.client_chaos_options.closeSettings()
        return done()
      end
      combo:setCurrentIndex(i)
      later(200, function()
        local look = {}
        for _, cell in ipairs(preview:getChildren()) do look[#look + 1] = cell.number:getFont() end
        look = table.concat(look, ' ')
        assert(#preview:getChildren() == 6 and look ~= last, 'the preview did not change on choice ' .. i)
        last = look
        holdStill(view, 'number_font_' .. i, look, step)
      end)
    end
    step()
  end)
end

-- the pointer rests on a widget for the picture: the engine reports its middle as the mouse, the widget gets its hover event
-- (O1242). Gives back the function that ends it
local function hoverOver(w)
  local real = g_window.getMousePosition
  local r = w:getRect()
  local x, y = r.x + math.floor(r.width / 2), r.y + math.floor(r.height / 2)
  g_window.getMousePosition = function() return {x = x, y = y} end
  signalcall(w.onHoverChange, w, true)
  return function()
    if not w:isDestroyed() then signalcall(w.onHoverChange, w, false) end
    g_window.getMousePosition = real
  end
end

-- the first visible widget under `root` that `test` takes
local function findWidget(root, test)
  for _, w in ipairs(root:recursiveGetChildren()) do
    if w:isVisible() and test(w) then return w end
  end
end

-- pictures of the hover on the cards of the open NPC shop: a rune, a tool, an armour (the server answers with the tooltip)
local function tradeHovers(view, done)
  local names = {{'cinders_trade_hover_rune', 'Dispel Rune'}, {'cinders_trade_hover_tool', 'Rope'},
    {'cinders_trade_hover_armor', 'Chain Armor'}}
  local i = 0
  local function step()
    i = i + 1
    local n = names[i]
    if not n then return done() end
    local card = findWidget(modules.game_npctradewindow.getWindow(), function(w)
      return type(w.plainTip) == 'string' and w.plainTip:sub(1, #n[2]) == n[2]
    end)
    if not card then
      log('fail no card ' .. n[2])
      return step()
    end
    local leave = hoverOver(card)
    later(1500, function()
      holdStill(view, n[1], 'hover ' .. n[2], function()
        leave()
        later(400, step)
      end)
    end)
  end
  step()
end

-- the store with the pointer on its first card
local function storeHover(view, done)
  if not topBar() or not topBar().runRaw then return done() end
  topBar().runRaw('Store')
  later(3500, function()
    local card = findWidget(rootWidget, function(w) return w.sel ~= nil and w.offerData ~= nil end)
    if not card then
      log('store hover: no card')
      return done()
    end
    hideCards() -- before the hover: closing the How it works card at the picture would take the tooltip with it
    local leave = hoverOver(card)
    later(900, function()
      holdStill(view, 'cinders_store_hover', (tostring(card:getTooltip()):gsub('%s+', ' ')), function()
        leave()
        closeStrayWindows()
        done()
      end)
    end)
  end)
end

-- Test-only conversation and stock, using the in-game renderer. No messages
-- or purchase requests are sent to an NPC, and no character data is changed.
local function npcTour(view, done)
  local talk, trade = modules.game_npctalk, modules.game_npctradewindow
  local game = modules.game_interface.getRootPanel()
  local logic = talk.NpcTalkLogic
  local function prepare()
    closeStrayWindows()
    modules.game_chaosnotify.hideAllNotifications()
    local layout = logic.desktopRect(game:getRect())
    local w = g_ui.createWidget('NpcTalkWindow', game)
    w:setSize({width = layout.width, height = layout.height})
    w:setPosition({x = layout.x, y = layout.y})
    local v = talk.NpcTalkView.new(w)
    v:setNpc({name = 'Maelis', title = 'Mercadora de Cinderhold',
      outfit = {type = 136, head = 58, body = 94, legs = 76, feet = 95, addons = 0}})
    local first = ChaosLocaleCore.toCp1252('Bem-vindo a Cinderhold. Veio buscar {suprimentos} ou saber das {missões}?')
    local reply = ChaosLocaleCore.toCp1252('Posso oferecer {armaduras}, {poções} e {ferramentas}. Quer ver a minha loja?')
    v:renderLog({{side = 'npc', who = 'Maelis', text = first},
      {side = 'player', who = 'Tester', text = 'Suprimentos'},
      {side = 'npc', who = 'Maelis', text = reply}}, false)
    v:setButtons({trade = true})
    v:setChips(logic.groups(logic.chips({first, reply}, {})))
    v:layoutChips(layout.width - 24)
    v:setQuickWidth(layout.width - 24)
    w:show()
    w:raise()
    holdStill(view, 'cinders_npc', 'sample dialogue', function()
      local rows = {}
      for _, item in ipairs({{266, 'Health Potion', 50}, {268, 'Mana Potion', 50}, {2854, 'Backpack', 20},
          {3003, 'Rope', 50}, {3457, 'Shovel', 10}, {3358, 'Chain Armor', 200}, {3148, 'Dispel Rune', 30}}) do
        rows[#rows + 1] = {Item.create(item[1]), item[2], 250, item[3], 0}
      end
      signalcall(g_game.onOpenNpcTrade, rows)
      signalcall(g_game.onPlayerGoods, 1200, {})
      later(900, function()
        holdStill(view, 'cinders_trade', 'sample stock', function()
          tradeHovers(view, function()
            signalcall(g_game.onCloseNpcTrade)
            w:destroy()
            storeHover(view, done)
          end)
        end)
      end)
    end)
  end
  if ChaosLocale then ChaosLocale.set('pt-BR', true) end
  later(1200, prepare)
end

-- Test-only campaign texts (owner 2026-12-15 / 2026-12-19, only=campaign_preview): sample messages fed to the client's
-- own opcode dispatch (ProtocolGame.onExtendedOpcode, the path a server message takes after the read), no request to the
-- server. The level band toast twice in a row, the toast waiting under an open window, the tracker row of an act quest
-- (no skip line) and the Journal's campaign page (no Go, no Skip chapter).
local function campaignTour(view, done)
  local cp = ChaosLocaleCore and ChaosLocaleCore.toCp1252 or function(s) return s end
  local proto = g_game.getProtocolGame()
  local function feed(opcode, msg)
    ProtocolGame.onExtendedOpcode(proto, opcode, json.encode(msg))
  end
  local function hint(text)
    feed(79, {action = 'levelhint', level = 55, message = cp(text)})
  end
  local goals = modules.game_goals
  local journal = function() return goals.getWindow() end
  local plan = {
    {'campaign_hint', function()
      hint('Fortaleza do Dízimo: nível recomendado 55 a 80')
      hint('Campos de Varn: nível recomendado 15 a 35')
      return 'two level hints: the first shows'
    end},
    {'campaign_hint_next', function()
      modules.game_chaosnotify.closeNotification()
      return 'the first closed: the second shows'
    end},
    {'campaign_tracker', function()
      modules.game_chaosnotify.hideAllNotifications()
      goals.setTrackerEnabled(true)
      feed(178, {action = 'welcome', data = {title = 'Campanha', step = 6, count = 27, chapter = 2, chapterName = 'Ato I',
        noSkip = true, rows = {{key = 'campaign_ato1_2', title = cp('Missão: derrote monstros em Campos de Varn (3 de 30).'),
          progress = 3, target = 30, state = 'open', hint = cp('Campos de Varn: nível recomendado 15 a 35')}}}})
      return 'act quest row, no skip line'
    end},
    {'campaign_journal', function()
      topBar().run('Main Quest')
      return 'the Journal on its Main Quest page'
    end},
    {'campaign_journal_page', function()
      local function step(i, ch, title, hint, state)
        return {i = i, key = 'campaign_' .. i, ch = ch, level = 0, title = cp(title), hint = cp(hint), state = state}
      end
      feed(178, {action = 'mq', data = {state = 0, noGo = true, step = 6, count = 9, epilogue = {},
        chapters = {{n = 1, name = cp('Prólogo'), intro = cp('Prólogo'), from = 1, to = 15, done = 4, total = 4},
          {n = 2, name = 'Ato I', intro = 'Ato I', from = 15, to = 35, done = 1, total = 5}},
        steps = {step(1, 1, 'Missão: fale com a Guardiã Ysolde em Acampamento de Brenmoor (diga "quest").',
            'Prólogo: nível recomendado 1 a 15', 'done'),
          step(2, 1, 'Missão: derrote monstros em Brenmoor em chamas (30 de 30).', 'Brenmoor em chamas: nível recomendado 1 a 5', 'done'),
          step(3, 1, 'Missão: chegue a Poço de Brenmoor.', 'Poço de Brenmoor: nível recomendado 10 a 15', 'done'),
          step(4, 1, 'Missão: derrote o Carniçal do Poço.', 'Poço de Brenmoor: nível recomendado 10 a 15', 'done'),
          step(5, 2, 'Missão: fale com a Guardiã Ysolde em Ostenvale (diga "quest").', 'Ato I: nível recomendado 15 a 35', 'done'),
          step(6, 2, 'Missão: derrote monstros em Campos de Varn (3 de 30).', 'Campos de Varn: nível recomendado 15 a 35', 'open'),
          step(7, 2, 'Missão: derrote monstros em Vau das Cinzas (0 de 30).', 'Vau das Cinzas: nível recomendado 20 a 35', 'todo'),
          step(8, 2, 'Missão: chegue a Fortaleza do Dízimo.', 'Fortaleza do Dízimo: nível recomendado 25 a 35', 'todo'),
          step(9, 2, 'Missão: derrote Grael.', 'Fortaleza do Dízimo: nível recomendado 25 a 35', 'todo')}}})
      local w = journal()
      assert(w and w:isVisible(), 'the Journal did not open')
      local go = w:recursiveGetChildById('goButton')
      assert(go and not go:isVisible(), 'Go still shown')
      return 'campaign page, no Go and no Skip chapter'
    end},
    {'campaign_hint_waits', function()
      -- the server's own toasts of the login out of the queue, so the one that waits is this hint
      modules.game_chaosnotify.hideAllNotifications()
      hint('Fortaleza do Dízimo: nível recomendado 55 a 80')
      return 'a level hint under the open Journal: it waits'
    end},
    {'campaign_hint_after_close', function()
      goals.hide()
      return 'the Journal closed: the waiting hint shows'
    end},
    -- the waypoint map (O1210) with a character half way through Terra: the whole world, a hunt chosen close by, the
    -- filters, a hunt not discovered
    {'waypoint_map', function()
      if goals.close then goals.close() elseif journal() then journal():hide() end
      local names = {{'prologo', 'Prólogo'}, {'ato1', 'Ato I'}, {'ato2', 'Ato II'}, {'ato3', 'Ato III'}, {'ato4', 'Ato IV'}}
      local acts, zones, rows = {}, {}, {}
      for i, n in ipairs(names) do acts[i] = {n = cp(n[2]), c = i < 4 and 'terra' or 'ceu'} end
      acts[6] = {n = cp('Capítulo I: Costa Partida'), c = 'confins', g = 1}
      for i, z in ipairs({{'brenmoor_em_chamas', 1, 1, 5, 'Brenmoor em Chamas'}, {'estrada_das_cinzas', 1, 5, 10, 'Estrada das Cinzas'},
          {'poco_de_brenmoor', 1, 10, 15, 'Poço de Brenmoor'}, {'campos_de_varn', 2, 15, 35, 'Campos de Varn'},
          {'minas_rachadas', 2, 24, 48, 'Minas Rachadas'}, {'vilas_dizimadas', 2, 35, 55, 'Vilas Dizimadas'},
          {'fortaleza_do_dizimo', 2, 55, 80, 'Fortaleza do Dízimo'}, {'suburbios_de_ostenvale', 3, 80, 110, 'Subúrbios de Ostenvale'},
          {'catacumbas_da_brasa_negra', 3, 110, 140, 'Catacumbas da Brasa Negra'}, {'catedral_de_ostenvale', 3, 140, 180},
          {'escadaria_partida', 4, 180, 195}, {'jardins_do_firmamento', 4, 195, 220}, {'casas_dos_servos', 4, 220, 240},
          {'muralhas_da_cidadela', 5, 240, 260}, {'saloes_do_coro', 5, 260, 285}, {'salao_do_coro', 5, 285, 300},
          {'costa_do_sal', 6, 400, 440}, {'covas_da_engrenagem', 6, 430, 465}}) do
        zones[i] = {z = z[1], k = z[2], lo = z[3], hi = z[4], b = (z[1] == 'fortaleza_do_dizimo' or z[1] == 'poco_de_brenmoor') and 1 or nil}
        if z[5] then rows[#rows + 1] = {z = z[1], n = cp(z[5]), a = acts[z[2]].n, lo = z[3], hi = z[4]} end
      end
      feed(131, {action = 'map', data = {lv = 118, here = 'ostenvale', acts = acts, zones = zones,
        cities = {{c = 'brenmoor', n = 'Brenmoor'}, {c = 'ostenvale', n = 'Ostenvale'}, {c = 'o_mirante', n = 'O Mirante'}}}})
      feed(131, {action = 'list', data = {city = 'Ostenvale', rows = rows}})
      return 'the whole world'
    end},
    {'waypoint_map_mine', function()
      modules.game_campaign.toMine()
      return 'the place of the character'
    end},
    {'waypoint_map_locked', function()
      modules.game_campaign.choose('jardins_do_firmamento')
      return 'a hunt not discovered'
    end},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then
      modules.game_chaosnotify.hideAllNotifications()
      return done()
    end
    local ok, how = pcall(shot[2])
    if not ok then log(('fail %s/%s: %s'):format(view.id, shot[1], tostring(how))) end
    later(900, function() holdStill(view, shot[1], ok and how or 'failed', step) end)
  end
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  if ChaosLocale then ChaosLocale.set('pt-BR', true) end
  later(1200, step)
end

-- Test-only bot HUD (O1215, only=bothud_preview): the helper's HUD with every section on, in both languages and in the
-- narrow size. The helper's config is replaced in memory for the pictures and put back; nothing is saved or cast.
local function botHudTour(view, done)
  local helper = modules.game_helper._Helper
  local real = helper.getHelperConfig
  local cfgHud = {enabled = true, size = 'Normal', showTargeting = true, showHealing = true, showHaste = true, showPlayer = true}
  local fake = {botHud = cfgHud, autoTargetEnabled = true, magicShooterEnabled = true, haste = {{enabled = true, id = 6}},
    training = {{enabled = false}}, spells = {{id = 1}, {id = 2}}, potions = {{id = 266}, {id = 268}}}
  local plan = {
    {'bothud_pt', 'pt-BR', 'Normal'}, {'bothud_en', 'en', 'Normal'}, {'bothud_compact', 'pt-BR', 'Compact'},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then
      helper.getHelperConfig = real
      ChaosBotHud.refreshBotHud()
      return done()
    end
    helper.getHelperConfig = function() return fake end
    cfgHud.size = shot[3]
    if ChaosLocale then ChaosLocale.set(shot[2], true) end
    local ok, err = pcall(ChaosBotHud.refreshBotHud)
    if not ok then log(('fail %s/%s: %s'):format(view.id, shot[1], tostring(err))) end
    later(900, function() holdStill(view, shot[1], ok and shot[3] or 'failed', step) end)
  end
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  later(1200, step)
end

-- Test-only pictures of the boss chest's level limit (O1183, only=dungeons_preview): sample `dungeon` payloads through the client's
-- own opcode dispatch, no request to the server, so it needs no server that sends `chestUpTo`. The tester is far above the real
-- limits: the state below the limit uses a made-up one.
local function dungeonsTour(view, done)
  local m = modules.game_dungeons
  local proto = g_game.getProtocolGame()
  local level = me():getLevel()
  local function show(upTo)
    ProtocolGame.onExtendedOpcode(proto, 109, json.encode({action = 'dungeon', data = {id = 13, title = 'The Unlit Priory',
      difficulty = 3, req = {level = 300}, loot = {{clientId = 3031, count = 6, name = 'gold coin'}},
      queue = {players = 0, estimated = 0}, chestUpTo = upTo, challenges = {
        {title = 'Speed Runner', points = 5, desc = 'Finish in under 6 minutes.', completed = false},
        {title = 'Flawless', points = 10, desc = 'Finish without anyone dying.', completed = false}}}}))
    m.doSelection(13)
    local chip = rootWidget:recursiveGetChildById('dungeonsWindow'):recursiveGetChildById('reqChest')
    assert(chip:isVisible() == (upTo ~= nil), 'wrong chest notice')
    assert(not upTo or chip:getText():find(tostring(upTo), 1, true), 'the chest notice has another level')
  end
  local plan = {
    {'dungeons_chest_above', function()
      assert(level > 500, 'the tester must be above level 500')
      m.show()
      show(500)
      return 'sample: limit 500, the character is above it'
    end},
    {'dungeons_chest_below', function() show(level + 500) return 'sample: a made-up limit above the character' end},
    {'dungeons_chest_none', function() show(nil) return 'sample: no limit (an older server)' end},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then
      m.hide()
      return done()
    end
    local ok, how = pcall(shot[2])
    if not ok then log(('fail %s/%s: %s'):format(view.id, shot[1], tostring(how))) end
    later(900, function() holdStill(view, shot[1], ok and how or 'failed', step) end)
  end
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  later(1200, step)
end

-- Test-only Slaughtering Grounds texts (O1177, only=slaughter_preview): the HUD, a boss wave and the rest between waves
-- with sample messages of slaughter.lua's own shape (opcode 135), nothing asked of the server.
local function slaughterTour(view, done)
  local function feed(action, data)
    ProtocolGame.onExtendedOpcode(g_game.getProtocolGame(), 135, json.encode({action = action, data = data}))
  end
  local curses = {{k = 'horde', r = 2, v = 2}, {k = 'frailty', r = 1, v = 6}}
  local function hud(o)
    local d = {w = 7, c = 6, st = 'wave', k = 4, n = 11, t = 74, all = 512, left = 3000, boss = false, xp = 10, loot = 20,
      gold = 210691, items = 14, curses = curses, rest = 3}
    for k, v in pairs(o or {}) do d[k] = v end
    feed('hud', d)
  end
  local best = {}
  for i, id in ipairs({3281, 3288, 3388, 3366, 3079, 3010, 3029, 3035}) do
    best[i] = {id = id, n = i > 6 and 3 or 1, r = ({16, 10, 5, 5, 4, 4, 3, 0})[i], name = 'sample ' .. i}
  end
  local plan = {
    {'slaughter_hud', function() hud() return 'a wave, two curses' end},
    {'slaughter_boss', function() hud({w = 10, c = 9, k = 0, n = 5, t = 17, boss = true, rest = 1}) return 'a boss wave, time short' end},
    {'slaughter_rest', function()
      hud({st = 'rest', c = 10, w = 10, t = 38})
      feed('rest', {w = 10, s = 38, lead = true, gold = 210691, items = 30, best = best, boss = false, xp = 10, loot = 20, fall = 50,
        offers = {{k = 'swiftness', side = 'monster', r = 1, v = 8, xp = 6, loot = 3,
            item = {id = 3281, name = 'Stormcharged Giant Sword of Frenzy', r = 4, kind = 'rare', tip = {name = 'Stormcharged Giant Sword of Frenzy'}}},
          {k = 'elites', side = 'monster', r = 3, v = 30, xp = 6, loot = 29,
            item = {id = 3388, name = 'Demon Armor of the Unhallowed Path', r = 5, kind = 'legendary', tip = {name = 'Demon Armor'}}}, {k = 'withering', side = 'player', r = 4, v = 40, xp = 30, loot = 16,
            item = {id = 45971, name = 'Ring of the Third Choice', r = 16, kind = 'unique', tip = {name = 'Ring of the Third Choice'}}}}})
      return 'three curses, the locked bag'
    end},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then feed('hide') return done() end
    local ok, how = pcall(shot[2])
    if not ok then log(('fail %s/%s: %s'):format(view.id, shot[1], tostring(how))) end
    later(900, function() holdStill(view, shot[1], ok and how or 'failed', step) end)
  end
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  if ChaosLocale then ChaosLocale.set('pt-BR', true) end
  later(1200, step)
end

-- Test-only chat pictures (O1217, only=chat_preview): the Channels menu of the floating chat as a login leaves it, then the
-- loot feed in its own window with sample kills of lootfilter.lua's own shape (opcode 238), then back in the chat.
local function chatTour(view, done)
  local function widget(id)
    return assert(modules.game_interface.getRootPanel():recursiveGetChildById(id), 'no ' .. id)
  end
  local function kill(k)
    local items = {}
    for i, id in ipairs({3031, 3281, 3388, 3029}) do
      items[i] = {n = i, id = id, c = i == 1 and 87 or 1, r = ({0, 5, 10, 0})[i], nm = 'sample ' .. i, left = 1}
    end
    ProtocolGame.onExtendedOpcode(g_game.getProtocolGame(), 238, json.encode({action = 'kill',
      data = {k = k, m = 'Sample', look = {type = 35}, items = items}}))
  end
  local plan = {
    {'chat_channels', function()
      local names = {}
      for _, t in ipairs(FloatChatLogic.barTabs(widget('consoleTabBar'))) do names[#names + 1] = t.name end
      signalcall(widget('chaosFloatChat').header.channels.onClick, widget('chaosFloatChat').header.channels)
      return 'tabs ' .. table.concat(names, ', ')
    end},
    {'loot_window', function()
      for _, w in ipairs(g_ui.getRootWidget():getChildren()) do
        if w:getClassName() == 'UIPopupMenu' then w:destroy() end
      end
      modules.game_lootfilter.setFeedDetached(true)
      for k = 1, 3 do kill(900000 + k) end
      return 'window ' .. tostring(widget('lootFeedWindow'):isVisible())
    end},
    {'loot_back', function()
      modules.game_lootfilter.setFeedDetached(false)
      local chat = modules.game_console.g_chat
      chat:getTabByName('Loot'):select()
      return 'window ' .. tostring(widget('lootFeedWindow'):isVisible())
    end},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then return done() end
    local ok, how = pcall(shot[2])
    if not ok then log(('fail %s/%s: %s'):format(view.id, shot[1], tostring(how))) end
    later(900, function() holdStill(view, shot[1], ok and how or 'failed', step) end)
  end
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  if ChaosLocale then ChaosLocale.set('pt-BR', true) end
  later(3000, step)
end

-- Test-only looks of the target's health bar (O1220, only=monsterbar_preview): every look with a made-up monster,
-- nothing asked of the server.
local function monsterBarTour(view, done)
  local bar = modules.game_monsterbar
  local plan = {
    {'monsterbar_normal', {name = 'Old Splitstone [38]', tier = 'normal', percent = 50, trail = 58}},
    {'monsterbar_magic', {name = 'Old Splitstone [38]', tier = 'magic', label = 'Magic', percent = 80, mods = {'Blazing'}}},
    {'monsterbar_rare', {name = 'Old Splitstone [38]', tier = 'rare', label = 'Rare', percent = 50, trail = 58, mods = {'Brutal', 'Swift'}}},
    {'monsterbar_legendary', {name = 'Old Splitstone [38]', tier = 'legendary', label = 'Legendary', percent = 64, trail = 72,
      mods = {'Blazing', 'Vampiric', 'Juggernaut'}}},
    {'monsterbar_miniboss', {name = 'Gorebristle [240]', tier = 'legendary', role = 'miniboss', label = 'Legendary', percent = 72,
      trail = 80, mods = {'Brutal', 'Stoneskin', 'Ruthless'}}},
    {'monsterbar_nemesis', {name = 'Ashen Revenant [240]', tier = 'nemesis', label = 'Nemesis', percent = 45, trail = 52,
      mods = {'Swift', 'Vampiric'}}},
    {'monsterbar_guardian', {name = 'Rot King [540]', tier = 'legendary', role = 'guardian', label = 'Legendary', percent = 58,
      trail = 66, mods = {'Venomous', 'Regenerating', 'Bulwark'}}},
    {'monsterbar_boss', {name = 'Kaelgor the Infernal Warlord [1450]', tier = 'boss', percent = 83, trail = 90}},
    {'monsterbar_omen', {name = 'Morvane [800]', tier = 'legendary', role = 'omen', percent = 37, trail = 45, mods = {'Shocking', 'Resistant'}}},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = plan[i]
    if not shot then bar.preview(nil) return done() end
    local ok, err = pcall(bar.preview, shot[2])
    if not ok then log(('fail %s/%s: %s'):format(view.id, shot[1], tostring(err))) end
    later(900, function() holdStill(view, shot[1], ok and 'made-up monster' or 'failed', step) end)
  end
  closeStrayWindows()
  modules.game_chaosnotify.hideAllNotifications()
  later(1200, step)
end

-- Explicit desktop test only. Dispatch the same panel events as the WASD bindings,
-- then check server positions after prediction and animation have both stopped.
local function walkTour(view, done)
  closeStrayWindows()
  local game = modules.game_interface.getRootPanel()
  local console = modules.game_console
  local wasChat = console.isChatEnabled()
  if wasChat then console.toggleChat() end
  game:focus()
  local origin = me():getPosition()
  local keys = {W = KeyW, A = KeyA, S = KeyS, D = KeyD}
  local function step(k, dx, dy, nextStep)
    local from = me():getPosition()
    local x, y = from.x + dx, from.y + dy
    signalcall(game.onKeyDown, game, keys[k], KeyboardNoModifier, k)
    signalcall(game.onKeyPress, game, keys[k], KeyboardNoModifier, 0, k)
    later(100, function()
      signalcall(game.onKeyUp, game, keys[k], KeyboardNoModifier)
      waitFor(function()
        local player = me()
        local p = player:getPosition()
        return p.x == x and p.y == y and p.z == from.z and not player:isPreWalking() and not player:isWalking()
      end, 4000, function()
        log(('walk %s confirmed %d,%d,%d'):format(k, x, y, from.z))
        later(250, nextStep)
      end, function()
        local p = me():getPosition()
        log(('fail walk %s expected %d,%d,%d got %d,%d,%d'):format(k, x, y, from.z, p.x, p.y, p.z))
        T.finish('movement failed')
      end)
    end)
  end
  later(600, function()
    if not g_game.isChaosFreestep() then return T.finish('continuous walking disabled') end
    local route = L.walkProbe(function(dx, dy)
      local tile = g_map.getTile({x = origin.x + dx, y = origin.y + dy, z = origin.z})
      return tile and tile:isWalkable(false) and tile:isPathable()
    end)
    if not route then return T.finish('no walkable turn nearby') end
    local i = 0
    local function advance()
      i = i + 1
      local d = route[i]
      if d then return step(d[1], d[3], d[4], advance) end
      local p = me():getPosition()
      if p.x ~= origin.x or p.y ~= origin.y or p.z ~= origin.z then return T.finish('unexpected final tile') end
      if wasChat then console.toggleChat() end
      holdStill(view, 'walk_probe', 'all four WASD directions confirmed', done)
    end
    advance()
  end)
end

-- the video tour (CHAOS_UITOUR_VIDEO=1): after every window, the backpacks open and close, then the waypoint stone of the city
-- (the campaign world): a zone start walked into first so the window has a zone, the stone walked onto, the window, a zone picked,
-- the travel. A step that cannot run is logged as a skip; the video goes on
local function walkTo(target, ms, near, after)
  local start = g_clock.millis()
  local function poll()
    local player = me()
    if not player then return after(false) end
    local p = player:getPosition()
    if L.dist(p, target) <= near then return after(true) end
    if g_clock.millis() - start >= ms then
      log(('walk to %d,%d,%d stopped at %d,%d,%d'):format(target.x, target.y, target.z, p.x, p.y, p.z))
      return after(false)
    end
    if not player:isWalking() and not player:isAutoWalking() then
      -- a long walk goes in hops the client can path (it finds no path far out of view): the hop's tile, else a
      -- walkable tile next to it
      local h = L.hop(p, target, 6, 4)
      local goal = h
      for r = 0, 3 do
        local found
        for dx = -r, r do
          for dy = -r, r do
            local t = not found and g_map.getTile({x = h.x + dx, y = h.y + dy, z = h.z})
            if t and t:isWalkable(false) then found = {x = h.x + dx, y = h.y + dy, z = h.z} end
          end
        end
        if found then goal = found break end
      end
      local ok, res = pcall(player.autoWalk, player, goal)
      if not ok or res == false then
        log(('autowalk to %d,%d,%d from %d,%d,%d refused (%s)'):format(goal.x, goal.y, goal.z, p.x, p.y, p.z, tostring(res)))
        -- no path to the hop: one plain step toward it, the way a player taps a key
        local dir = L.stepDir(p, {x = p.x + L.sign(goal.x - p.x), y = p.y + L.sign(goal.y - p.y), z = p.z})
        if dir then g_game.walk(dir) end
      end
    end
    later(1000, poll)
  end
  poll()
end

local function containers()
  local out = {}
  for _, c in pairs(g_game.getContainers() or {}) do out[#out + 1] = c end
  return out
end

local function backpackTour(view, done)
  closeStrayWindows()
  local player = me()
  local bag = player and player:getInventoryItem(InventorySlotBack)
  if not bag then
    skips = skips + 1
    log('skip backpack: no backpack worn')
    return later(L.GAP_MS, done)
  end
  for _, c in ipairs(containers()) do pcall(g_game.close, c) end
  later(800, function()
    g_game.open(bag, nil)
    waitFor(function() return #containers() > 0 and containers()[1] end, L.OPEN_WAIT_MS, function(c)
      holdStill(view, 'backpack_open', 'the backpack opened', function()
        local inner
        for _, it in ipairs(c:getItems() or {}) do
          if it:isContainer() then inner = it break end
        end
        local function closeAll()
          for _, k in ipairs(containers()) do pcall(g_game.close, k) end
          waitFor(function() return #containers() == 0 end, L.OPEN_WAIT_MS, function()
            holdStill(view, 'backpack_closed', 'every backpack closed', done)
          end, function()
            log('a backpack stayed open')
            done()
          end)
        end
        if not inner then
          log('no bag inside the backpack')
          return closeAll()
        end
        local n = #containers()
        g_game.open(inner, c)
        waitFor(function() return #containers() > n end, L.OPEN_WAIT_MS, function()
          holdStill(view, 'backpack_inner', 'a bag inside the backpack opened', closeAll)
        end, function()
          log('the inner bag did not open')
          closeAll()
        end)
      end)
    end, function()
      skips = skips + 1
      log('skip backpack: the backpack did not open')
      done()
    end)
  end)
end

local function campaignWindow()
  local w = rootWidget:recursiveGetChildById('campaignWindow')
  return w and w:isVisible() and w or nil
end

local function waypointTour(view, done)
  if not cfg.stone then
    skips = skips + 1
    log('skip waypoint: no stone position (CHAOS_UITOUR_STONE)')
    return later(L.GAP_MS, done)
  end
  closeStrayWindows()
  local home = me():getPosition()
  local function atStone()
    waitFor(campaignWindow, 15000, function(w)
      local rows = {}
      for _, r in ipairs(w.zoneList:getChildren()) do
        if r.level then rows[#rows + 1] = r end
      end
      holdStill(view, 'waypoint_window', ('the waypoint window, %d zones'):format(#rows), function()
        local row = rows[1]
        if not row then
          log('the waypoint window lists no zone yet')
          w:hide()
          return later(L.GAP_MS, done)
        end
        local from = me():getPosition()
        signalcall(row.onClick, row)
        modules.game_campaign.travel()
        waitFor(function() return L.dist(me():getPosition(), from) > 8 end, 10000, function()
          local p = me():getPosition()
          log(('waypoint travel to %d,%d,%d'):format(p.x, p.y, p.z))
          later(1500, function() holdStill(view, 'waypoint_travel', 'arrived by the waypoint', done) end)
        end, function()
          log('the waypoint did not move the character')
          done()
        end)
      end)
    end, function()
      skips = skips + 1
      log('skip waypoint: no waypoint window on the stone')
      done()
    end)
  end
  local function toStone()
    -- next to the stone on foot, then one step onto it (the client paths round a forcefield, never onto it)
    walkTo(cfg.stone, 120000, 1, function(ok)
      if not ok then
        skips = skips + 1
        log('skip waypoint: the stone was not reached on foot')
        return done()
      end
      local d = L.stepDir(me():getPosition(), cfg.stone)
      if d then g_game.walk(d) end
      later(1500, atStone)
    end)
  end
  if cfg.start and L.dist(home, cfg.start) < 200 then
    log(('walk to the zone start %d,%d,%d'):format(cfg.start.x, cfg.start.y, cfg.start.z))
    walkTo(cfg.start, 180000, 2, function(ok)
      if ok then
        later(4000, function() holdStill(view, 'waypoint_zone', 'the zone start: its waypoint opens', toStone) end)
      else
        toStone()
      end
    end)
  else
    toStone()
  end
end

local language

-- the search of the Settings window (O1260), as a player types it: the results, a result opened on its page, nothing found
local function settingsSearchTour(view, done)
  closeStrayWindows()
  local options = modules.client_chaos_options
  options.openSettings('general')
  local window = rootWidget:recursiveGetChildById('settingsWindow')
  local edit = window:recursiveGetChildById('searchEdit')
  local function results()
    local body = window:recursiveGetChildById('pageSearch'):getChildById('body')
    return body:getChildren()
  end
  local queries = ChaosLocale.lang == 'pt-BR' and { 'musica', 'ambiente', 'tela cheia', 'fps', 'texto', 'painel', 'zzzz' }
    or { 'music', 'ambient', 'shadow', 'fps', 'text', 'panel', 'zzzz' }
  local i = 0
  local function step()
    i = i + 1
    local query = queries[i]
    if not query then
      options.escape() -- out of the search
      assert(window:isVisible() and edit:getText() == '', 'Escape did not leave the search first')
      options.escape()
      assert(not window:isVisible(), 'the second Escape did not close the window')
      return later(L.GAP_MS, done)
    end
    edit:setText(query)
    local rows = results()
    for _, row in ipairs(rows) do log(('search %s: %s | %s'):format(query, row.name:getText(), row.path:getText())) end
    assert((#rows == 0) == (query == 'zzzz'), 'search ' .. query .. ': ' .. #rows .. ' results')
    holdStill(view, 'settings_search_' .. i, query, function()
      if #rows == 0 then return step() end
      signalcall(rows[1].onClick, rows[1])
      assert(edit:getText() == '', 'a result leaves the search')
      later(200, function() holdStill(view, 'settings_found_' .. i, query, step) end)
    end)
  end
  later(L.DRAW_MS, function() holdStill(view, 'settings_search_0', 'the search field', step) end)
end

-- Disposable-client fixtures for text width; no orders or purchases are submitted.
local function textTour(view, done)
  local orb = modules.game_orbexchange
  local opts = modules.client_chaos_options
  local notify = modules.game_chaosnotify
  local function settings()
    orb.hide()
    opts.openSettings('general')
    later(L.DRAW_MS, function()
      holdStill(view, 'settings_general', 'the mirrored General page', function()
        opts.openSettings('access')
        later(L.DRAW_MS, function()
          holdStill(view, 'settings_access', 'the Accessibility page', function()
            opts.escape()
            notify.hideAllNotifications()
            done()
          end)
        end)
      end)
    end)
  end
  local function notice()
    notify.hideAllNotifications()
    notify.addNotification('TRIAL', tr('Trial open: %s on %s. It opens at level %d and you have reached it. The first clear opens a pair of special nodes.',
          'The Iron Gauntlet', 'Cruel', 250))
        later(L.DRAW_MS, function()
      holdStill(view, 'trial_notification', 'localized toast with the full trial name', settings)
    end)
  end
  orb.show()
  later(L.DRAW_MS, function()
    local window = rootWidget:recursiveGetChildById('orbExchangeWindow')
    assert(window and window:isVisible(), 'Orb Exchange did not open')
    local form = window.bookPanel.formFrame
    local proto = g_game.getProtocolGame()
    local function feed(action, data)
      ProtocolGame.onExtendedOpcode(proto, 209, json.encode({action = action, data = data}))
    end
    feed('wallet', {gold = 999999999999, have = {transmutation = 100000}})
    form.qtyEdit:setText('100000')
    form.priceEdit:setText('19999.99')
    later(L.DRAW_MS, function()
      holdStill(view, 'orb_exchange_long', 'quantity 100000, price 19999.99, wallet 999999999999', function()
        orb.hide()
        notice()
      end)
    end)
  end)
end

-- Focused copy review. Use the same window order and fixtures for every revision.
local function copyReview(view, done)
  closeStrayWindows()
  local notify = modules.game_chaosnotify
  local opts = modules.client_chaos_options
  local orb = modules.game_orbexchange
  local function clearPopups()
    hideById('helpWindow')
    notify.hideAllNotifications()
  end
  local function deliver(opcode, action, data)
    ProtocolGame.onExtendedOpcode(g_game.getProtocolGame(), opcode, json.encode({action = action, data = data}))
  end
  local shots = {
    {'settings_access', function(nextFn)
      opts.openSettings('access')
      holdStill(view, 'settings_access', 'Accessibility', function()
        opts.escape()
        nextFn()
      end)
    end},
    {'game_crafting__salvage', function(nextFn)
      local crafting = modules.game_crafting
      local function readSalvage(route)
        local win = rootWidget:recursiveGetChildById('craftingWindow')
        local page = win and win:recursiveGetChildById('salvagePanel')
        assert(win and win:isVisible() and page and page:isVisible(), 'Crafting did not show Salvage')
        local rect = win:getRect()
        log(('copy review Salvage %s %s: y=%d h=%d screen=%d'):format(view.id, route, rect.y, rect.height, view.height))
        local line = L.fitLine(view, 'game_crafting__salvage', win:getId(), win.chaosFitTried)
        if line then log(line) end
      end
      crafting.openCrafting('salvage')
      later(L.DRAW_MS, function()
        readSalvage('direct')
        crafting.hideCrafting()
        later(L.CLOSE_MS, function()
          crafting.openCrafting('forge')
          later(L.DRAW_MS, function()
            crafting.hideCrafting()
            later(L.CLOSE_MS, function()
              crafting.openCrafting('salvage')
              later(L.DRAW_MS, function()
                readSalvage('after Forge')
                holdStill(view, 'game_crafting__salvage', 'Salvage opened after Crafting Bench', function()
                  crafting.hideCrafting()
                  nextFn()
                end)
              end)
            end)
          end)
        end)
      end)
    end},
    {'orb_exchange_long', function(nextFn)
      orb.show()
      later(L.DRAW_MS, function()
        local win = rootWidget:recursiveGetChildById('orbExchangeWindow')
        assert(win and win:isVisible(), 'Orb Exchange did not open')
        local form = win.bookPanel.formFrame
        deliver(209, 'wallet', {gold = 999999999999, have = {transmutation = 100000}})
        form.qtyEdit:setText('100000')
        form.priceEdit:setText('19999.99')
        holdStill(view, 'orb_exchange_long', 'Long wallet and amounts', function()
          orb.hide()
          nextFn()
        end)
      end)
    end},
    {'game_bestiary__kill_tasks', function(nextFn)
      tourEntry(view, {name = 'game_bestiary__kill_tasks', text = 'Kill Tasks'}, nextFn, false)
    end},
    {'game_skills', function(nextFn)
      local dock = modules.game_chaosdock.ChaosDock
      dock.setEnabled(true)
      if dock.isOpen() then dock.close() end
      assert(dock.route('Skills'), 'Skills is missing from the side dock')
      waitFor(function()
        local sheet = rootWidget:recursiveGetChildById('skillWindow')
        return sheet and sheet:isVisible()
      end, 8000, function()
        -- A visible dock is still sliding in from the right.
        later(L.DRAW_MS, function()
          clearPopups()
          hideById('minimapWindow')
          local panel = rootWidget:recursiveGetChildById('chaosDock')
          assert(panel and panel:getX() + panel:getWidth() <= view.width + 1, 'the Skills dock is outside the viewport')
          deliver(176, 'hud', {b = 16, p = 0, n = 0, e = true, m = true})
          local chip = findWidget(rootWidget, function(w)
            return w.getText and w:getText() == '16 Tokens'
          end)
          assert(chip, 'expected the 16 Tokens fixture to be visible')
          local rect = chip:getRect()
          log(('copy review Tokens %s: x=%d y=%d w=%d h=%d'):format(view.id, rect.x, rect.y, rect.width, rect.height))
          still(view, 'game_skills', 'Skills dock with 16 Tokens and minimap closed')
          later(L.HOLD_MS, function()
            dock.close()
            nextFn()
          end)
        end)
      end, function()
        log('fail no visible Skills panel')
        nextFn()
      end)
    end},
    {'task_notice', function(nextFn)
      notify.addNotification('TASK_COMPLETE', tr('You completed the Dragon task and received 100 points!'), nil, 718)
      holdStill(view, 'task_notice', 'Legacy task toast', function()
        clearPopups()
        nextFn()
      end)
    end},
  }
  local i = 0
  local function step()
    i = i + 1
    local shot = shots[i]
    if not shot then return done() end
    if not wanted(shot[1]) then return step() end
    clearPopups()
    shot[2](step)
  end
  step()
end

local function tourView(view, done)
  local profile = os.getenv('UT_PROFILE')
  local level = me():getLevel()
  if cfg.only and cfg.only.game_skills then
    local function hideAutomaticPopups()
      hideById('helpWindow')
      modules.game_chaosnotify.hideAllNotifications()
      later(250, hideAutomaticPopups)
    end
    hideAutomaticPopups()
  end
  log(('actual %s level %d %s %dx%d'):format(ChaosLocale.lang, level, view.id, view.width, view.height))
  assert(not language or ChaosLocale.lang == language, 'wrong language')
  local expected = ({new = 1, staff = 1200, ['1500'] = 1500})[profile]
  assert(not expected or level == expected, 'wrong character level')
  if profile == 'new' then assert(me():getExperience() == 0, 'unexpected character XP') end
  if cfg.only and cfg.only.copy_review then return copyReview(view, done) end
  if cfg.only and cfg.only.menu_audit then
    closeStrayWindows()
    return T.audit(view, done, topbarGlobal, later, waitFor, still, log)
  end
  if cfg.only and cfg.only.number_font then return numberFontTour(view, done) end
  if cfg.only and cfg.only.bothud_preview then return botHudTour(view, done) end
  if cfg.only and cfg.only.walk_probe then return walkTour(view, done) end
  if cfg.only and cfg.only.settings_search then return settingsSearchTour(view, done) end
  if cfg.only and cfg.only.campaign_preview then return campaignTour(view, done) end
  if cfg.only and cfg.only.dungeons_preview then return dungeonsTour(view, done) end
  if cfg.only and cfg.only.slaughter_preview then return slaughterTour(view, done) end
  if cfg.only and cfg.only.chat_preview then return chatTour(view, done) end
  if cfg.only and cfg.only.monsterbar_preview then return monsterBarTour(view, done) end
  if cfg.only and cfg.only.npc_preview and cfg.only.panels_preview then
    return panelTour(view, function() npcTour(view, done) end)
  end
  if cfg.only and cfg.only.npc_preview then return npcTour(view, done) end
  if cfg.only and cfg.only.panels_preview then return panelTour(view, done) end
  closeStrayWindows()
  local i = 0
  local plan, skipped = L.plan(treeHubs(), cfg.only)
  if view == cfg.views[1] then
    log(('plan %d windows, %d left out'):format(#plan, #skipped))
    for _, s in ipairs(skipped) do log(('left out %s: "%s" %s'):format(s.name, s.text, s.why)) end
  end
  local function step()
    i = i + 1
    local item = plan[i]
    if not item then
      if cfg.only and cfg.only.text_audit then return textTour(view, done) end
      return done()
    end
    tourEntry(view, item, step, item.text == 'Quest Tracker')
  end
  later(L.DRAW_MS, function()
    if wanted(L.SCREENS.hud) then still(view, L.SCREENS.hud, 'every window closed') end
    later(L.HOLD_MS, step)
  end)
end

local function characterNames()
  local out = {}
  for _, c in ipairs(type(G) == 'table' and G.characters or {}) do out[#out + 1] = c.name end
  return out
end

local function screenStills(name, extra, after)
  if not wanted(name) then return after() end
  eachView(function(view, done) holdStill(view, name, extra, done) end, after)
end

local function reviewReconnect(after)
  if not (cfg.only and cfg.only.copy_review and wanted('screen_charlist')) then return after() end
  local screen = rootWidget:getChildById('chaosCharSelect')
  local button = screen and screen:recursiveGetChildById('autoReconnect')
  assert(button and button:isVisible(), 'Reconnect button is missing')
  if not g_settings.getBoolean('autoReconnect', false) then button.onClick() end
  log('copy review reconnect on: ' .. button:getText())
  screenStills('charlist_reconnect_on', 'Auto reconnect on', function()
    button.onClick()
    log('copy review reconnect off: ' .. button:getText())
    after()
  end)
end

local function enter(nextFn)
  local names = characterNames()
  local cs = modules.client_chaos_charselect and modules.client_chaos_charselect.CharSelect -- sandboxed: never in _G
  if cs and cs.choose then pcall(cs.choose, names[L.pickCharacter(names, cfg.character) or 1]) end
  CharacterList.doLogin()
  waitFor(function() return me() ~= nil end, 120000, function()
    later(10000, function()
      if not me() then
        log('fail in the game, then out again within 10 s')
        return T.finish('entry failed')
      end
      closeStrayWindows()
      local p = me():getPosition()
      log(('entered at %d,%d,%d'):format(p.x, p.y, p.z))
      nextFn()
    end)
  end, function()
    log('fail not in the game after 120 s')
    T.finish('entry failed')
  end)
end

local function login(nextFn)
  EnterGame.doLogin(cfg.account, cfg.password)
  waitFor(function()
    return (CharacterList and CharacterList.isVisible and CharacterList.isVisible()) or g_game.isOnline()
  end, 120000, function()
    log('character list shown')
    nextFn()
  end, function()
    log('fail no character list in 120 s')
    T.finish('login failed')
  end)
end

local function start()
  local fs = rawget(_G, 'ChaosFirstStart')
  waitFor(function() return not (fs and fs.blocking and fs.blocking()) end, 60000, function()
    if cfg.only and cfg.only.locale_switch then
      local function link()
        return rootWidget:recursiveGetChildById('chaosLangLink')
      end
      if not g_settings.getBoolean('uitour-o1270-selected', false) then
        assert(ChaosLocale.lang == 'en', 'the probe must start in English')
        waitFor(link, 10000, function()
          local menu = ChaosLocale.showMenu(link())
          for _, option in ipairs(menu:getChildren()) do
            local ok, label = pcall(function() return option:getText() end)
            if ok and label:find(ChaosLocale.name('pt-BR'), 1, true) then
              g_settings.set('uitour-o1270-selected', true)
              log('choosing Portuguese through the login language menu')
              return signalcall(option.onClick, option)
            end
          end
          error('Portuguese was not offered on the login language menu')
        end, function() T.finish('login language menu missing') end)
        return
      end
      assert(ChaosLocale.lang == 'pt-BR', 'normal selection did not persist')
      waitFor(link, 10000, function()
        local splash = rootWidget:recursiveGetChildById('chaosPressKey')
        log('login language after reload: ' .. link():getText())
        log('login splash after reload: ' .. splash:getChildById('text'):getText())
        assert(link():getText() == ChaosLocale.buttonText(), 'login link still shows the previous language')
        screenStills(L.SCREENS.login, 'after normal language selection', function()
          login(function()
            screenStills(L.SCREENS.charlist, 'Portuguese character list', function() T.finish('ok') end)
          end)
        end)
      end, function() T.finish('login was not rebuilt') end)
      return
    end
    if language then assert(ChaosLocale.set(language, true)) end
    log('ready')
    screenStills(L.SCREENS.login, 'login screen', function()
      login(function()
        if g_game.isOnline() then
          log('in the game without a character list')
          return T.finish('no character list')
        end
        screenStills(L.SCREENS.charlist, 'character list', function()
          reviewReconnect(function()
          enter(function()
            if not topBar() or not topBar().runRaw then
              log('fail no ChaosTopBar.runRaw')
              return T.finish('no menu')
            end
            if cfg.video then
              log('video start')
              return eachView(function(view, done)
                tourView(view, function() backpackTour(view, function() waypointTour(view, done) end) end)
              end, function()
                log('video end')
                later(1500, function() T.finish('ok') end)
              end)
            end
            eachView(tourView, function() T.finish('ok') end)
          end)
          end)
        end)
      end)
    end)
  end, function()
    log('fail the first-start check holds the login')
    T.finish('login failed')
  end)
end

-- a Lua destroy of a widget that is already gone logs the Lua caller (the engine's "attempt to destroy widget two times"
-- names only an id like widget16074; seen at every tour's exit, 2026-12-10). Only while the tour is armed; kept to the
-- end of the process on purpose: the second destroy comes from a module that unloads after this one.
function T.watchDestroy()
  if type(UIWidget) ~= 'table' or type(UIWidget.destroy) ~= 'function' or T.rawDestroy then return end
  T.rawDestroy = UIWidget.destroy
  UIWidget.destroy = function(self, ...)
    local ok, dead = pcall(function() return self:isDestroyed() end)
    if ok and dead then
      local id = '?'
      pcall(function() id = tostring(self:getId()) end)
      g_logger.warning(L.destroyLine(id, debug.traceback('', 2)))
    end
    return T.rawDestroy(self, ...)
  end
end

-- Only log event names and numeric connection codes. Login messages can
-- contain private data and must not enter the artifact.
local entryEvents = {
  onConnectionError = function(_, code) log('connection error ' .. tostring(tonumber(code) or 'unknown')) end,
  onLoginError = function() log('login error') end,
  onGameStart = function() log('game started') end,
  onGameEnd = function() log('game ended') end,
  onDeath = function() log('character died') end,
}

function T.init()
  local err
  cfg, err = L.parseEnv(os.getenv)
  if not cfg then
    if err ~= 'off' then log('not armed: ' .. tostring(err)) end
    return
  end
  language = os.getenv('UT_LANGUAGE')
  if language == 'auto' or language == '' then language = nil end
  local names = {}
  for _, v in ipairs(cfg.views) do names[#names + 1] = ('%s %dx%d'):format(v.id, v.width, v.height) end
  log('armed, views ' .. table.concat(names, ', '))
  connect(g_game, entryEvents)
  T.watchDestroy()
  later(L.WATCHDOG_MS, function() T.finish('watchdog') end)
  later(L.START_MS, start)
end

function T.terminate()
  if cfg then disconnect(g_game, entryEvents) end
  for _, e in ipairs(events) do removeEvent(e) end
  events = {}
end
