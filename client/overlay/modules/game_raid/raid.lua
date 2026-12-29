-- The Ashen Sepulchre (the weekly raid): the raid window (this week's lockouts and saved raids, the boss journal, the
-- vendor), the in-raid HUD under the character plate and the mechanic call-outs over the map.
-- Server: server/data/scripts/chaos/raid.lua, extended opcode 213 (JSON {action, data}, chunked by Chaos.sendChunked and
-- joined by ProtocolGame.registerExtendedJSONOpcode).
--   client -> server  open | start | continue {id} | join {id} | leave | buy {key} | journal | query
--   server -> client  info, journal, hud, alert {text, kind}, loot {boss, eligible, lines}, end {text}, msg {text, ok},
--                     closeInfo (shapes in raidview.lua)
-- Pure helpers: raidview.lua (raidview_test.lua). The buff bar shows the boss debuffs (Sundered, Hexed, Withering Hex).

local OPCODE = 213
local V = RaidView

local window, hud, callout
local info, journal, journalCur
local viewportWidth, viewportHeight
local journalRequested = false
local tab = 'lock'
local bossTab = 1
local data -- the last hud data
local receivedAt = 0
local tickEvent, hideEvent, calloutEvent
local handlers = {}
local reported = {}

local function now() return g_clock.seconds() end

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[raid] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function send(action, payload)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = payload or {} }))
  end
end

local function child(w, id)
  return w and w:recursiveGetChildById(id)
end

-- ---------------------------------------------------------------- the window
local function addLabel(parent, style, text, color)
  local l = g_ui.createWidget(style, parent)
  l:setText(text)
  if color then l:setColor(color) end
  return l
end

local function addRow(list, title, sub, state, button, onClick, enabled)
  local row = g_ui.createWidget('RaidRow', list)
  row:getChildById('title'):setText(title)
  row:getChildById('sub'):setText(sub or '')
  row:setTooltip(sub or '')
  row:getChildById('state'):setText(state or '')
  local b = row:getChildById('button')
  if button then
    b:setText(button)
    b:setEnabled(enabled ~= false)
    b.onClick = onClick
  else
    b:setVisible(false)
  end
  return row
end

local function requestJournal()
  if journal or journalRequested then return end
  journalRequested = true
  send('journal')
end

local function placeRaidBoss()
  if not window then return end
  local stage = child(window, 'weekStage')
  local actor = stage:getChildById('actor')
  local compact = g_app.isMobile() or rootWidget:getWidth() < 1100
  stage:getChildById('backdrop'):setImageClip(compact and {x = 205, y = 126, width = 707, height = 316}
    or {x = 0, y = 0, width = 912, height = 442})
  local rect = RaidStage.actor(stage.bossKey, compact, stage:getWidth(), stage:getHeight())
  if rect and g_things and stage.bossKey == 'hexmaw' then
    local thing = g_things.getThingType(rect.look, ThingCategoryCreature)
    if thing then
      local pixels = thing:getExactSize(0, math.min(2, thing:getNumPatternX() - 1), 0, 0, 0)
      rect = RaidStage.actor(stage.bossKey, compact, stage:getWidth(), stage:getHeight(), pixels)
    end
  end
  actor:setVisible(rect ~= nil)
  if rect then
    if actor.stageLook ~= rect.look then
      actor:setOutfit({type = rect.look})
      actor.stageLook = rect.look
    end
    actor:setPosition({x = stage:getX() + rect.x, y = stage:getY() + rect.y})
    actor:setSize({width = rect.width, height = rect.height})
  end
end

-- Display only complete lines. The scrollbar's units are lines, not pixels.
local function showNoteLines()
  local stage = child(window, 'weekStage')
  if not stage or not stage.noteLines then return end
  local scroll = child(window, 'weekNotesScroll')
  local first = math.floor(scroll:getValue()) + 1
  local last = math.min(first + stage.notePage - 1, #stage.noteLines)
  child(window, 'weekBossIntro'):setText(table.concat(stage.noteLines, '\n', first, last))
end

local function updateWeekNotes()
  local stage = child(window, 'weekStage')
  if not stage then return end
  local notes, scroll = child(window, 'weekNotes'), child(window, 'weekNotesScroll')
  local width, height = notes:getWidth(), notes:getHeight()
  if width <= 0 or height <= 0 then return end
  local measure = child(window, 'weekNoteMeasure')
  local lines = RaidView.wrapNotes(stage.noteText or '', width, function(text)
    measure:setText(text)
    return measure:getTextSize().width
  end)
  -- The 16 px glyphs advance by 13 px in verdana-11px-rounded.
  stage.noteLines = lines
  stage.notePage = math.max(0, 1 + math.floor((height - 18) / 13))
  local overflow = stage.notePage > 0 and #lines > stage.notePage
  scroll:setMaximum(overflow and (#lines - stage.notePage) or 0)
  scroll:setVisible(overflow)
  showNoteLines()
end

local function renderStage()
  local lock = type(info.lock) == 'table' and info.lock or {}
  local bosses = type(lock.bosses) == 'table' and lock.bosses or {}
  bossTab = math.max(1, math.min(bossTab, #bosses))
  local rail = child(window, 'weekBosses')
  local rows = V.lockRows(info)
  for i = rail:getChildCount(), #rows + 1, -1 do
    rail:getChildByIndex(i):destroy()
  end
  for i, row in ipairs(rows) do
    local choice = rail:getChildByIndex(i)
    if not choice then
      choice = g_ui.createWidget('RaidBossChoice', rail)
      choice:setWidth(214)
      choice.onClick = function()
        bossTab = i
        child(window, 'weekNotesScroll'):setValue(0)
        renderStage()
      end
    end
    choice:setText(row.text .. '\n' .. row.state)
    choice:setChecked(i == bossTab)
    choice:setTooltip(row.looted and tr('You can still help others: no loot until the reset.')
      or tr('Kill it this week for personal loot.'))
  end
  local boss = type(bosses[bossTab]) == 'table' and bosses[bossTab] or {}
  local entry = journal and journal[bossTab]
  local j = type(entry) == 'table' and entry or nil
  local stage = child(window, 'weekStage')
  stage.bossKey = boss.k
  child(window, 'weekBossName'):setText(boss.n and V.bossName(boss.n) or '')
  stage.noteText = j and table.concat({tostring(j.intro or ''), tostring(j.roles or '')}, '\n\n') or ''
  child(window, 'weekBossLoot'):setText(j and V.stageRewardSummary(j.loot, journalCur) or '')
  local rewards = V.stageItems(j and j.loot)
  local slots = child(window, 'weekLootItems')
  slots:setHeight(#rewards > 0 and 34 or 0)
  for i, slot in ipairs(slots:getChildren()) do
    local item = rewards[i]
    slot:setVisible(item ~= nil)
    if item then
      slot:setItemId(item.id)
      slot:setItemCount(item.count)
      local name = item.name
      slot:setTooltip(name and (item.rare and tr('Rare raid unique: %s', name) or name) or '')
    end
  end
  placeRaidBoss()
  scheduleEvent(updateWeekNotes, 0)

  child(window, 'weekSummary'):setText(V.lockSummary(info))
  for i, segment in ipairs(child(window, 'weekSegments'):getChildren()) do
    local row = type(bosses[i]) == 'table' and bosses[i] or nil
    segment:setVisible(row ~= nil)
    segment:setBackgroundColor(row and row.l == true and '#f0e4d0' or '#2f2821')
  end
  requestJournal()
end

local function renderSaved(list)
  local saved = {} -- the saved raids; an entry that is no table is left out
  for _, s in ipairs(type(info.saved) == 'table' and info.saved or {}) do
    if type(s) == 'table' then saved[#saved + 1] = s end
  end
  if #saved == 0 then
    addLabel(list, 'RaidWrap', tr('No raid of yours this week. Open a new one alone or with a party of up to 15.'), '#9b8c77')
  end
  local hasAction = false
  for _, s in ipairs(saved) do
    local r = V.savedRow(s)
    local id = s.id
    local action = r.action
    local row = addRow(list, r.title, r.progress, r.next, action and V.actionText(action) or nil, function()
      if action == 'continue' then send('continue', { id = id }) elseif action == 'join' then send('join', { id = id }) end
    end, action == 'continue' or action == 'join')
    row:getChildById('title'):setColor(r.color)
    if action == 'continue' then
      local button = row:getChildById('button')
      button:setImageSource('/images/chaos/kit/button_primary')
      button:setColor('#1e1006')
    end
    hasAction = hasAction or action == 'continue' or action == 'join'
  end
  return hasAction, #saved
end

local function renderJournal(list)
  if type(journal) ~= 'table' then
    addLabel(list, 'RaidJournalWrap', tr('Loading the journal...'), '#9b8c77')
    requestJournal()
    return
  end
  local bar = g_ui.createWidget('UIWidget', list)
  bar:setHeight(24)
  bar:setLayout(UIHorizontalLayout.create(bar))
  for i, b in ipairs(journal) do
    local t = g_ui.createWidget('RaidBossTab', bar)
    t:setText(tostring(i))
    t:setWidth(32)
    t:setTooltip(tostring(b.n or ''))
    t:setChecked(i == bossTab)
    t.onClick = function()
      bossTab = i
      modules.game_raid.render()
    end
  end
  local j = V.journalBoss(journal[bossTab] or journal[1], bossTab, journalCur)
  addLabel(list, 'RaidHead', j.title, '#ec8233')
  addLabel(list, 'RaidJournalWrap', j.intro, '#b5a68e')
  addLabel(list, 'RaidJournalWrap', j.roles, '#5c93d9')
  addLabel(list, 'RaidJournalWrap', j.phases, '#f0e4d0')
  addLabel(list, 'RaidHead', tr('Mechanics'), '#e3c04f')
  for _, m in ipairs(j.mech) do addLabel(list, 'RaidJournalWrap', m) end
  addLabel(list, 'RaidHead', tr('Personal loot (once a week per character)'), '#e3c04f')
  for _, l in ipairs(j.loot) do addLabel(list, 'RaidJournalWrap', '- ' .. l, '#b5a68e') end
end

local function renderVendor(list)
  local v = type(info.vendor) == 'table' and info.vendor or {}
  addLabel(list, 'RaidHead', V.walletLine(v), '#ec8233')
  addLabel(list, 'RaidWrap', tr('The stock changes with the weekly reset. Gear is fixed: these modifiers at these tiers.'),
    '#9b8c77'):setMarginBottom(8)
  for _, e in ipairs(type(v.stock) == 'table' and v.stock or {}) do
    local r = V.vendorRow(e, v.marks, v.cur)
    local key = e.k
    addRow(list, r.name, r.sub, r.limit, r.button, function() send('buy', { key = key }) end, r.can)
  end
end

function render()
  if not window or not info then return end
  local list = child(window, 'list')
  local weekly = tab == 'lock'
  list:destroyChildren()
  list:setVisible(not weekly)
  child(window, 'listScroll'):setVisible(not weekly)
  child(window, 'weekPanel'):setVisible(weekly)
  for name, id in pairs({ lock = 'tabLock', journal = 'tabJournal', vendor = 'tabVendor' }) do
    child(window, id):setChecked(name == tab)
  end
  child(window, 'record'):setText(V.recordLine(info))
  local savedAction = false
  if weekly then
    renderStage()
    local saved = child(window, 'savedRaids')
    saved:destroyChildren()
    local savedCount
    savedAction, savedCount = renderSaved(saved)
    child(window, 'savedFrame'):setHeight(savedCount == 0 and 38 or savedCount == 1 and 61 or 107)
  elseif tab == 'journal' then
    renderJournal(list)
  else
    renderVendor(list)
  end
  local st = V.startState(info)
  local start = child(window, 'startButton')
  start:setText(st.text)
  start:setEnabled(st.can)
  start:setChecked(savedAction)
  start:setTooltip(st.why or '')
  child(window, 'leaveButton'):setVisible(info.inRaid == true)
end

function showTab(name)
  tab = name
  render()
end

function hide()
  if window then window:hide() end
end

function toggle()
  if window and window:isVisible() then
    hide()
  else
    send('open')
  end
end

function start()
  send('start')
end

function leave()
  send('leave')
end

local function onInfo(d)
  info = d
  if not window then return end
  -- O774: only an info the player asked for (show) opens the window; a reply to its buttons only updates it
  if not window:isVisible() and not V.opensOnInfo(false, d) then return end
  if not window:isVisible() then
    child(window, 'message'):setText('')
    journalRequested = false
    local width, height = rootWidget:getWidth(), rootWidget:getHeight()
    if viewportWidth ~= width or viewportHeight ~= height then
      viewportWidth, viewportHeight = width, height
      local w, h = math.min(1160, width - 20), RaidStage.windowHeight(height)
      window:setRect({x = math.floor((width - w) / 2), y = math.floor((height - h) / 2), width = w, height = h})
    end
    window:show()
  end
  render()
  window:raise()
  window:focus()
end

-- ---------------------------------------------------------------- HUD
local function place()
  local mapPanel = hud and hud:getParent()
  if ChaosHudMove and ChaosHudMove.isMoved(hud) then return end -- the player put it somewhere (game_hudmove)
  local plate = rootWidget:recursiveGetChildById('chaosHud')
  if not mapPanel or not plate or not plate:isVisible() then return end
  local r = plate:getRect()
  local bottom = r.y + r.height
  local buffs = rootWidget:recursiveGetChildById('buffBar')
  if buffs and buffs:isVisible() then
    local b = buffs:getRect()
    bottom = math.max(bottom, b.y + b.height)
  end
  local top = bottom + 8 - mapPanel:getY()
  if hud:getMarginTop() ~= top then hud:setMarginTop(top) end
end

local function updateClock()
  if not hud or not data then return end
  local left = V.left(data.enrage, receivedAt, now())
  local text, color = V.enrageText(data, left)
  local clock = child(hud, 'clock')
  clock:setText(text)
  clock:setColor(color)
  clock:setVisible(text ~= '')
end

local function stopTick()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
end

local function tick()
  tickEvent = nil
  updateClock()
  place()
  if data then tickEvent = scheduleEvent(tick, 500) end
end

local function renderHud()
  if not hud or not data then return end
  child(hud, 'title'):setText(V.hudTitle(data))
  child(hud, 'boss'):setText(V.bossLine(data))
  local bar = child(hud, 'bossBar')
  bar:setVisible(data.state == 'fight')
  bar:setPercent(tonumber(data.hp) or 100)
  bar:setText(string.format('%d%%', tonumber(data.hp) or 100))
  bar:setBackgroundColor(data.enraged and '#c01010' or '#8a1010') -- bar.bossEnraged / bar.boss
  local phase = V.phaseLine(data)
  child(hud, 'phase'):setText(phase)
  child(hud, 'phase'):setVisible(phase ~= '')
  local prog = child(hud, 'progress')
  prog:setPercent(V.progress(data))
  prog:setText(tr('%d / %d bosses slain', tonumber(data.done) or 0, tonumber(data.total) or 0))
  prog:setBackgroundColor('#8a3a10') -- bar.run
  child(hud, 'counts'):setText(V.countsLine(data))
  local stacks = V.stacksLine(data)
  child(hud, 'stacks'):setText(stacks)
  child(hud, 'stacks'):setVisible(stacks ~= '')
  local alerts = child(hud, 'alerts')
  alerts:destroyChildren()
  for _, a in ipairs(type(data.alerts) == 'table' and data.alerts or {}) do
    g_ui.createWidget('RaidAlertLabel', alerts):setText(tostring(a))
  end
  updateClock()
end

local function hideHud()
  stopTick()
  if hideEvent then removeEvent(hideEvent) hideEvent = nil end
  if hud then hud:hide() end
  data = nil
end

local function onHud(d)
  local fresh = not data
  data = d
  receivedAt = now()
  if hideEvent then removeEvent(hideEvent) hideEvent = nil end
  if fresh or not hud:isVisible() then
    place()
    hud:show()
    hud:raise()
  end
  renderHud()
  stopTick()
  tick()
end

local function showCallout(text, kind)
  if not callout then return end
  callout:setText(tostring(text or ''))
  callout:setColor(V.alertColor(kind))
  -- below the menu bar and the boss bar (they sit over the top of the map)
  local parent = callout:getParent()
  if parent then
    local rects = {}
    for _, id in ipairs({ 'chaosMenuBar', 'monsterBar', 'monsterBarMech' }) do
      local w = rootWidget:recursiveGetChildById(id)
      if w and w:isVisible() then
        local r = w:getRect()
        rects[#rects + 1] = { r.y, r.height }
      end
    end
    local top = V.calloutTop(rects, parent:getY(), 120)
    if callout:getMarginTop() ~= top then callout:setMarginTop(top) end
  end
  callout:show()
  callout:raise()
  if calloutEvent then removeEvent(calloutEvent) end
  calloutEvent = scheduleEvent(function()
    calloutEvent = nil
    if callout then callout:hide() end
  end, V.alertSeconds(kind) * 1000)
end

local function message(text, ok)
  if window and window:isVisible() then
    local m = child(window, 'message')
    m:setText(tostring(text or ''))
    m:setColor(ok and '#5fb35a' or '#e3c04f')
  elseif modules.game_textmessage and text then
    modules.game_textmessage.displayFailureMessage(tostring(text))
  end
end

-- ---------------------------------------------------------------- protocol
local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local d = type(msg.data) == 'table' and msg.data or {}
  local a = msg.action
  if a == 'info' then
    onInfo(d)
  elseif a == 'journal' then
    journal = type(d.bosses) == 'table' and d.bosses or {}
    journalCur = d.cur -- 'tokens': the raid pays Conquest Tokens (O871)
    if window and window:isVisible() and tab ~= 'vendor' then render() end
  elseif a == 'hud' then
    onHud(d)
  elseif a == 'alert' then
    showCallout(d.text, d.kind)
  elseif a == 'loot' then
    showCallout(V.lootSummary(d), d.eligible and 'kill' or 'fall')
  elseif a == 'end' then
    showCallout(d.text, 'door')
    hideHud()
  elseif a == 'msg' then
    message(d.text, d.ok)
  elseif a == 'closeInfo' then
    hide()
  end
end

-- offline rendering and tests: feed a server message as if it came on the opcode
function receive(msg)
  onMessage(nil, OPCODE, type(msg) == 'string' and json.decode(msg) or msg)
end

function getState()
  return { window = window and window:isVisible() or false, hud = hud and hud:isVisible() or false, tab = tab,
    boss = data and data.boss or nil, callout = callout and callout:isVisible() and callout:getText() or nil }
end

local function addMenu()
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.addEntry and not handlers.menu then
    handlers.menu = pcall(api.addEntry, 'adventure',
      { text = 'Raid: Ashen Sepulchre', icon = 'infinitytower', modules = { 'game_raid' }, fns = { 'toggle' } })
  end
end

local function onGameStart()
  addMenu()
  send('query')
end

local function onGameEnd()
  hide()
  hideHud()
  if callout then callout:hide() end
  info, journal, journalRequested = nil, nil, false
end

function init()
  g_ui.importStyle('raid')
  handlers.opcode = safe('opcode', onMessage)
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  local function make(style, parent)
    local ok, w = pcall(g_ui.createWidget, style, parent)
    if ok and w then
      w:hide()
      return w
    end
    g_logger.warning('[raid] ' .. style .. ' not loaded: ' .. tostring(w))
    return nil
  end
  local map = modules.game_interface.getMapPanel()
  hud = make('RaidHud', map)
  -- dragged by its title (the rest stays click-through), spot saved per character (game_hudmove)
  if hud and ChaosHudMove then
    ChaosHudMove.attach(hud, 'raidHud', { panel = false, handles = { hud.title }, otui = '/modules/game_raid/raid',
      style = 'RaidHud', onDefault = place })
  end
  callout = make('RaidCallout', map)
  window = make('RaidWindow', rootWidget)
  if window then
    local stage = child(window, 'weekStage')
    stage:getChildById('backdrop'):setImageSource('/images/activities/stage/AshenSepulchre.png')
    local scroll = child(window, 'weekNotesScroll')
    connect(scroll, {onValueChange = showNoteLines})
    child(window, 'weekNotes').onMouseWheel = function(_, _, direction)
      if not scroll:isVisible() then return false end
      scroll:setValue(scroll:getValue() + (direction == MouseWheelUp and -1 or 1))
      return true
    end
    stage.onGeometryChange = function()
      placeRaidBoss()
      scheduleEvent(updateWeekNotes, 0)
    end
  end
  pcall(function() modules.game_howitworks.attach(window, 'raid') end) -- game_howitworks: the ? button
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, handlers.opcode)
  connect(g_game, handlers.game)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, handlers.game or {})
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  stopTick()
  if hideEvent then removeEvent(hideEvent) hideEvent = nil end
  if calloutEvent then removeEvent(calloutEvent) calloutEvent = nil end
  if hud and ChaosHudMove then ChaosHudMove.detach(hud) end
  for _, w in ipairs({ hud, callout, window }) do
    if w then w:destroy() end
  end
  hud, callout, window, data, info, journal = nil, nil, nil, nil, nil, nil
  handlers = {}
end
