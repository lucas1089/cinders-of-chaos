-- Store pouches (server data/scripts/chaos/pouches.lua, extended opcode 226, JSON {action, data}).
--   client -> server  open | sync | set {rules} | tidy (Organize, O1196: the backpack's items into the pouches) | runebag (every `poll` seconds: what the purse's Rune Bag holds)
--                     Auto Seller window (server autosell.lua): as_open | as_sync | sell | asrar {tier, on} |
--                     aslist {op = add|remove|clear, item} | aspause {on} | asevery {minutes = 0|5|10|15|30|60}
--   server -> client  settings {rules, ids = {loot, orbs, keys} (client ids), titles, owned (on open), rarities, open, saved}
--                     autoseller {unlocked, needs, paused, interval, intervals, nextIn, tiers, list, slots, cooldown, cooldownMax, last, notice, open}
--                     runebag {engine, counts = {[client id] = n}, bag, poll} (O509: the magic runes in the Rune Bag of the purse;
--                       runebagcount.lua adds them to LocalPlayer:getInventoryCount, only when engine is true)
-- The pouches themselves are ordinary containers (use = open). The Loot Bag rules window (right-click the Loot Bag >
-- "Pouch settings", or the Loot Filter's "Loot Bag" button) and the Auto Seller, the page "autosell" of the Loot window
-- (game_lootfilter, UI revamp batch 4; Hunt > Loot > Auto Seller in the hub, or the Loot Bag window's Auto Seller
-- button; owner 2026-10-13: "Tire os comandos do autosell e coloque no topmenu"). Logic: pouchesview.lua,
-- autosellerview.lua.

local OPCODE = 226
local V = PouchesView
local AV = AutoSellerView
local RB = RuneBagCount

local window
local asWindow        -- the Auto Seller page (AutoSellerPanel inside the Loot window)
local asUi = {}       -- its widgets by id (they sit in its two cards)
local asHooks         -- the page hooks given to game_lootfilter
local AS_PAGE = 'autosell'
local asState = AV.normalize(nil)
local asStateAt = 0 -- os.time when the state came (the cooldown counts down from it)
local asKnown = false -- the server has sent the state at least once this session
local asTick = nil
local asChecks = {}
local function watchLanguage(fn)
  local locale = rawget(_G, 'ChaosLocale')
  if locale and locale.watch then locale.watch('game_pouches', fn) end
end
local rules = V.normalize(nil)
local ids, titles, owned, rarities = {}, {}, nil, {}
local saved = nil -- false: the server says these rules were never saved (O1214)
local updating = false
local handlers = {}
local reported = {}

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[pouches] ' .. name .. ': ' .. tostring(res))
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

-- grow the window to its content once the wrapped labels have their height (pouchesview.lua V.fitHeight)
local minHeight = nil -- the .otui height (440 x 460, a phone 600 x 520), read when the window is made
local function fitWindow()
  addEvent(function()
    if not window or window:isDestroyed() then return end
    local last = window.storeButton:isVisible() and window.storeButton or window.status
    local h = V.fitHeight({ top = window:getY(), contentBottom = last:getY() + last:getHeight(),
      savedHeight = window.savedLabel:getHeight(), buttonHeight = window.sellButton:getHeight(),
      paddingBottom = window:getPaddingBottom(), minHeight = minHeight or window:getHeight() })
    if h ~= window:getHeight() then window:setHeight(h) end
  end)
end

local function refreshWindow()
  if not window then return end
  updating = true
  for _, k in ipairs(V.FLAGS) do
    if window[k] then window[k]:setChecked(rules[k] == true) end
  end
  local combo = window.rarityCombo
  combo:clearOptions()
  for i, name in ipairs(V.rarityOptions(rarities)) do combo:addOption(name, V.RARITY_IDS[i]) end
  combo:setCurrentIndex(V.rarityIndex(rules.minRarity))
  combo:setEnabled(rules.gear == true)
  window.status:setText(V.statusText(owned, titles.loot, saved))
  window.storeButton:setVisible(type(owned) == 'table' and not owned.loot)
  fitWindow()
  window:setText(titles.loot or tr('Loot Bag'))
  updating = false
end

local function onUiChange()
  if updating or not window then return end
  local r = {}
  for _, k in ipairs(V.FLAGS) do r[k] = window[k]:isChecked() end
  local opt = window.rarityCombo:getCurrentOption()
  r.minRarity = opt and tonumber(opt.data) or rules.minRarity
  rules = V.normalize(r)
  window.rarityCombo:setEnabled(rules.gear)
  send('set', { rules = rules })
end

-- ---------------------------------------------------------------- the Auto Seller window
local function asLeft()
  return AV.cooldownLeft(asState.cooldown, os.time() - asStateAt)
end

local function refreshAutoSeller()
  if not asWindow then return end
  updating = true
  local s = asState
  local tip = AV.lockedTooltip(s)
  local left = asLeft()
  asUi.sellButton:setText(AV.sellText(left))
  asUi.sellButton:setEnabled(AV.sellEnabled(s, left))
  asUi.lastSale:setText(AV.lastSaleText(s.last))
  for i, t in ipairs(s.tiers) do
    local cb = asChecks[i]
    if cb then
      cb:setChecked(t.on)
      cb:setEnabled(s.unlocked)
      cb:setTooltip(tip or '')
    end
  end
  asUi.corpseCheck:setChecked(not s.paused)
  local every = asUi.everyCombo
  every:clearOptions()
  for _, o in ipairs(AV.intervalOptions(s.intervals)) do every:addOption(o.text, o.minutes) end
  every:setCurrentIndex(AV.intervalIndex(s.intervals, s.interval))
  every:setEnabled(s.unlocked)
  every:setTooltip(tip or '')
  asUi.listText:setText(AV.listText(s.list, s.slots))
  for _, id in ipairs({ 'corpseCheck', 'itemEdit', 'addButton', 'removeButton', 'clearButton', 'sellButton' }) do
    local w = asUi[id]
    if not s.unlocked then
      w:setEnabled(false)
    elseif id ~= 'sellButton' then
      w:setEnabled(true)
    end
    if id ~= 'sellButton' or tip then w:setTooltip(tip or '') end
  end
  asUi.notice:setText(s.notice or (tip or ''))
  updating = false
end

local function stopTick()
  if asTick then removeEvent(asTick) asTick = nil end
end

local function lootWindow()
  return modules.game_lootfilter
end

local function asOpen()
  local lf = lootWindow()
  return asWindow ~= nil and lf ~= nil and lf.isLootOpen ~= nil and lf.isLootOpen(AS_PAGE)
end

local function tick()
  asTick = nil
  if not asWindow or not asOpen() then return end
  refreshAutoSeller()
  if asLeft() > 0 then asTick = scheduleEvent(safe('tick', tick), 1000) end
end

local function onAutoSeller(d)
  asState = AV.normalize(d)
  asStateAt = os.time()
  asKnown = true
  refreshAutoSeller()
  local lf = lootWindow()
  if asState.open and asWindow and lf and lf.openLoot and not asOpen() then
    lf.openLoot(AS_PAGE, true) -- the answer of a request: no new request
  end
  stopTick()
  tick()
end

-- the page opens at once; its onShow asks the server for the state (as_open), the answer fills it
function showAutoSeller()
  local lf = lootWindow()
  if asWindow and lf and lf.openLoot then
    lf.openLoot(AS_PAGE)
  else
    send('as_open')
  end
end

function hideAutoSeller()
  stopTick()
  if asOpen() then lootWindow().hide() end
end

function toggleAutoSeller()
  if asOpen() then hideAutoSeller() else showAutoSeller() end
end

function autoSellerList(op)
  if not asWindow then return end
  local req = AV.listRequest(op, asUi.itemEdit:getText())
  if req then
    send('aslist', req)
    if op ~= 'clear' then asUi.itemEdit:setText('') end
  end
end

local function onRarityCheck(widget, checked)
  if updating or not widget.tierKey then return end
  local req = AV.rarityRequest(widget.tierKey, checked)
  if req then send('asrar', req) end
end

local function onCorpseCheck(widget, checked)
  if updating then return end
  send('aspause', { on = checked == true })
end

local function onEveryChange(widget)
  if updating then return end
  local opt = widget:getCurrentOption()
  local req = opt and AV.everyRequest(opt.data)
  if req then send('asevery', req) end
end

local function buildAutoSeller()
  local lf = lootWindow()
  local host = lf and lf.lootPage and lf.lootPage(AS_PAGE)
  if not host then
    g_logger.warning('[pouches] no Loot window page for the Auto Seller (game_lootfilter missing)')
    return
  end
  local ok, ui = pcall(g_ui.createWidget, 'AutoSellerPanel', host)
  if not ok or not ui then
    g_logger.warning('[pouches] Auto Seller page not loaded: ' .. tostring(ui))
    return
  end
  asWindow = ui
  asUi = {}
  for _, id in ipairs({ 'sellButton', 'lastSale', 'corpseCheck', 'everyCombo', 'notice', 'itemEdit', 'addButton',
      'removeButton', 'clearButton', 'rarityRow', 'rarityRow2', 'listText' }) do
    asUi[id] = asWindow:recursiveGetChildById(id)
  end
  local mobile = g_app and type(g_app.isMobile) == 'function' and g_app.isMobile() == true
  for i, t in ipairs(AV.TIERS) do
    local cb = g_ui.createWidget('AutoSellerRarityCheck', i <= AV.ROW_SIZE and asUi.rarityRow or asUi.rarityRow2)
    cb:setId('rarity_' .. t.key)
    cb:setColor(t.color)
    cb.tierKey = t.key
    cb.onCheckChange = safe('rarity', onRarityCheck)
    asChecks[i] = cb
  end
  -- each box as wide as its text; again after a language switch in game ("Magic" is shorter than "Mágica", O1097)
  local function nameChecks()
    for i, t in ipairs(AV.TIERS) do
      local cb = asChecks[i]
      if cb and not cb:isDestroyed() then
        cb:setText(tr(t.name))
        cb:setWidth(AV.checkWidth(cb:getTextSize().width, mobile and AV.CHECK_TEXT_OFFSET_MOBILE))
      end
    end
  end
  nameChecks()
  watchLanguage(nameChecks)
  asUi.corpseCheck.onCheckChange = safe('corpse', onCorpseCheck)
  asUi.everyCombo.onOptionChange = safe('every', onEveryChange)
  asHooks = { onShow = function() send('as_open') end, onHide = stopTick }
  lf.registerPage(AS_PAGE, asHooks)
  refreshAutoSeller()
end

-- ---------------------------------------------------------------- the Rune Bag in the purse (O509)
-- LocalPlayer:getInventoryCount counts the equipped items and the open containers; the server says what the purse's Rune Bag
-- holds and runebagcount.lua adds it (only with the engine patch, so the hotkey really finds the rune). The count function
-- is wrapped once at game start and given back at game end. The action bar and the helper call it as before.
local PURSE_SLOT = 11 -- the inventory slot of the purse (the engine's store inbox), as game_bagpanel
local runeState = RB.newState()
local runeOriginal, runePoll

local function lockFlagOf(item)
  local okF, v = pcall(function() return item:getCustomAttribute(3) end) -- ChaosItemAttr.LOCKED
  return okF and tonumber(v) or 0
end

-- the container lies directly in the purse: its item sits in a container whose item is the purse
local function inPurse(container)
  local ci = container:getContainerItem()
  local pos = ci and ci:getPosition()
  if not pos or pos.x ~= 65535 or pos.y < 0x40 then return false end
  local parent = g_game.getContainer(pos.y - 0x40)
  local pi = parent and parent:getContainerItem()
  local ppos = pi and pi:getPosition()
  return ppos ~= nil and ppos.x == 65535 and ppos.y == PURSE_SLOT
end

-- the open containers that are the Rune Bag of the purse (the Rune Bag has the stock backpack's look; the pouch lock flag
-- and the server's id tell it from a backpack)
local function openRuneBags()
  local out = {}
  if not ids.runes then return out end
  for _, c in pairs(g_game.getContainers() or {}) do
    local okC = pcall(function()
      if c:isClosed() then return end
      local ci = c:getContainerItem()
      if ci and ci:getId() == ids.runes and lockFlagOf(ci) ~= 0 and inPurse(c) then
        local items = {}
        for _, it in ipairs(c:getItems()) do items[#items + 1] = { id = it:getId(), count = it:getCount() } end
        out[#out + 1] = { inPurseBag = true, items = items }
      end
    end)
    if not okC then return {} end
  end
  return out
end

local function seenInOpenBags(id)
  return RB.openSeen(openRuneBags(), id)
end

local function refreshBars()
  local ab = modules.game_actionbar
  if ab and ab.updateInventoryItems then pcall(ab.updateInventoryItems) end
end

local function installRuneCount()
  if runeOriginal or not LocalPlayer or not LocalPlayer.getInventoryCount then return end
  runeOriginal = LocalPlayer.getInventoryCount
  LocalPlayer.getInventoryCount = RB.wrap(runeOriginal, runeState, seenInOpenBags)
end

local function removeRuneCount()
  if runeOriginal then
    LocalPlayer.getInventoryCount = runeOriginal
    runeOriginal = nil
  end
end

local function stopRunePoll()
  if runePoll then removeEvent(runePoll) runePoll = nil end
end

local function scheduleRunePoll()
  stopRunePoll()
  runePoll = scheduleEvent(function()
    runePoll = nil
    if not g_game.isOnline() then return end
    send('runebag')
    scheduleRunePoll()
  end, RB.pollMs(runeState))
end

function onRuneBag(data)
  if RB.apply(runeState, data) then refreshBars() end
end

-- for other modules and tests: how many of rune `id` (client id) the purse's Rune Bag adds to the client's count
function getRuneBagExtra(id)
  return RB.extra(runeState, id, seenInOpenBags)
end

local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' or type(msg.data) ~= 'table' then return end
  if msg.action == 'autoseller' then
    onAutoSeller(msg.data)
    return
  end
  if msg.action == 'runebag' then
    onRuneBag(msg.data)
    return
  end
  if msg.action ~= 'settings' then return end
  local d = msg.data
  rules = V.normalize(d.rules)
  saved = d.saved
  if type(d.ids) == 'table' then ids = d.ids end
  if type(d.titles) == 'table' then titles = d.titles end
  if type(d.rarities) == 'table' then rarities = d.rarities end
  if type(d.owned) == 'table' then owned = d.owned end
  refreshWindow()
  if d.open and window then
    window:show()
    window:raise()
    window:focus()
  end
end

function showSettings()
  send('open')
end

function hideSettings()
  if window then window:hide() end
end

function toggleSettings()
  if window and window:isVisible() then hideSettings() else showSettings() end
end

-- O1196: the items of the backpack go to the pouches of their kind; the server moves them and answers with a chat line
function organize()
  send('tidy')
end

-- the Auto Seller sells everything in the Loot Bag (server autosell.lua, every 30 s); the server checks the unlock
-- and the cooldown and answers with the window state
function sellAll()
  send('sell')
end

-- for the helper (game_helper, helper_sell.lua): what the server last said about the Auto Seller, without a window.
-- known: the state came; unlocked: the store unlock is there; cooldown: seconds left of the 30 s limit.
function getAutoSeller()
  return { known = asKnown, unlocked = asState.unlocked == true, cooldown = asKnown and asLeft() or 0 }
end

-- ask the server for the state (the answer does not open the window)
function syncAutoSeller()
  send('as_sync')
end

function openStore()
  if modules.game_shop and modules.game_shop.toggle then modules.game_shop.toggle() end
end

-- for other modules and tests
function getState()
  return { rules = rules, ids = ids, owned = owned, visible = window and window:isVisible() or false }
end

local function lockFlag(item)
  local ok, v = pcall(function() return item:getCustomAttribute(3) end) -- ChaosItemAttr.LOCKED
  return ok and tonumber(v) or 0
end

-- the name of a pouch item (bag panel page tooltips, O557), nil when the item is no store pouch
function pouchTitle(item)
  if not item or not item.getId then return nil end
  local ok, id = pcall(function() return item:getId() end)
  if not ok then return nil end
  return V.pouchTitle(id, lockFlag(item), ids, titles)
end

local function hookMenu()
  local gi = modules.game_interface
  if not gi or not gi.addMenuHook then return end
  gi.addMenuHook('chaosPouch', tr('Pouch settings'), safe('menu', function() showSettings() end),
    safe('menuCondition', function(_, lookThing, useThing)
      local thing = useThing or lookThing
      if not thing or not thing.isItem or not thing:isItem() then return false end
      return V.isLootPouch(thing:getId(), lockFlag(thing), ids)
    end))
  gi.addMenuHook('chaosPouch', tr('Organize into the pouches'), safe('organize', function() organize() end),
    safe('organizeCondition', function(_, lookThing, useThing)
      local thing = useThing or lookThing
      if not thing or not thing.isItem or not thing:isItem() then return false end
      return V.canOrganize(thing:getId(), thing:isContainer(), thing:getPosition(), lockFlag(thing), ids)
    end))
end

local function onGameStart()
  owned = nil
  hookMenu()
  send('sync')
  RB.reset(runeState)
  installRuneCount()
  send('runebag')
  scheduleRunePoll()
end

local function onGameEnd()
  stopRunePoll()
  removeRuneCount()
  RB.reset(runeState)
  hideSettings()
  hideAutoSeller()
  asState = AV.normalize(nil)
  asKnown = false
end

function init()
  g_ui.importStyle('pouches')
  handlers.opcode = safe('opcode', onExtendedOpcode)
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  local ok, ui = pcall(g_ui.createWidget, 'PouchesWindow', rootWidget)
  if ok and ui then
    window = ui
    minHeight = ui:getHeight()
    window:hide()
    for _, k in ipairs(V.FLAGS) do
      window[k].onCheckChange = safe('ui', onUiChange)
    end
    window.rarityCombo.onOptionChange = safe('ui', onUiChange)
  else
    g_logger.warning('[pouches] window not loaded: ' .. tostring(ui))
  end
  g_ui.importStyle('autoseller')
  buildAutoSeller()
  ProtocolGame.registerExtendedOpcode(OPCODE, handlers.opcode)
  connect(g_game, handlers.game)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  watchLanguage(nil)
  stopRunePoll()
  removeRuneCount()
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedOpcode, OPCODE)
  local gi = modules.game_interface
  if gi and gi.removeMenuHook then pcall(gi.removeMenuHook, 'chaosPouch') end
  stopTick()
  if window then window:destroy() window = nil end
  local lf = lootWindow()
  if asHooks and lf and lf.unregisterPage then lf.unregisterPage(AS_PAGE, asHooks) end
  asHooks = nil
  if asWindow and not asWindow:isDestroyed() then asWindow:destroy() end
  asWindow = nil
  asUi = {}
  asChecks = {}
  handlers = {}
end
