-- Next Goals (server/data/scripts/chaos/goals.lua, extended opcode 178): the goals of the character's level band, the
-- gear path and hunts of the band and the next unlocks, and a compact tracker on screen. The pure parts: goalsview.lua
-- (GoalsView, tested by goalsview_test.lua). Menu: Adventure > Next Goals and Adventure > Quest Tracker (added with
-- ChaosTopBar.addEntry). The "where" buttons open a window or put a mark on the minimap.
-- UI revamp batch 5 (audit H1): this module hosts the Journal, one window with the tabs Next Goals / Main Quest / Goal
-- Board / Bounty Board / Kill Tasks / Quest Log. journalPage(key) gives game_goalboard and game_bounty the page they
-- fill, registerPage(key, {onShow, onHide}) tells them when it opens and closes, openJournal(key, quiet) shows it.
--   client -> server  open | close | tracker | welcomeSkip | mqOpen | mqSkip {scope} | mqGo {step}
--   server -> client  goals {...} (chunked) | tracker {rows} | ascension {rows} | spellquest {rows} | tales {rows} |
--                     welcome {...} |
--                     mq {...} (chunked: the whole main quest, O551) | done {text}

local OPCODE = 178
local V = GoalsView
local SETTING_TRACKER = 'chaos_goals_tracker'
local SETTING_FOLDED = 'chaos_goals_tracker_folded'

local window, panel, tracker -- window: the Journal; panel: its Next Goals page (GoalsPanel)
local scheduleAnchor
local st = V.new()
local menuAdded = false
local buffer = ''

local function send(action)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = {} }))
  end
end

-- an action with data (the main quest buttons)
function sendData(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

-- O761: the Helper's Auto setup was pressed (game_helperrotation autosetup_ui.lua): the main quest's first step is done
function helperSetUp()
  if g_game.isOnline() then sendData('mqHelper') end
end

-- the state of the channel for the main quest window (mainquest.lua, another file of the module)
function mqState()
  return st
end

-- the Quest Log (mods/game_questlog, base patch 0263): the campaign as its quest lines (GoalsView.mqQuestLines), and a
-- fresh state asked when it opens (its refreshCampaign draws it when the answer comes)
function campaignQuestLines()
  return V.mqQuestLines(st and st.mq)
end

function requestCampaign()
  if g_game.isOnline() then sendData('mqOpen') end
end

local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end

local function status(text)
  pcall(function() modules.game_textmessage.displayStatusMessage(text) end)
end

-- ---------------------------------------------------------------- where: windows and map marks
local function callPath(path, args)
  local mod, fn = path:match('^([%w_]+)%.(.+)$')
  local m = mod and modules[mod]
  local f = type(m) == 'table' and rawget(m, fn) or nil
  if type(f) ~= 'function' then
    return false
  end
  local ok = pcall(f, unpack(args or {}))
  return ok
end

local function markOnMap(pos, label)
  local mm = modules.game_minimap
  local widget = mm and rawget(mm, 'minimapWidget')
  if widget then
    -- this engine's minimap has no addFlag: the mark is a minimap widget (base patch 0005 shim, style MinimapFlag; V28)
    if type(widget.addFlag) == 'function' then
      pcall(function() widget:addFlag(pos, 0, label) end)
    elseif type(widget.addWidget) == 'function' then
      pcall(function() widget:addWidget('/data/images/game/minimap/flag0.png', { width = 11, height = 11 }, pos, label) end)
    end
    pcall(function() widget:setCameraPosition(pos) end)
  end
  status(tr('Marked on your map: %s', label ~= '' and label or string.format('%d, %d, %d', pos.x, pos.y, pos.z)))
end

-- O761: the main quest's first step points at the Helper: it opens on its Auto setup button, which blinks with a hint
-- (game_helperrotation onboarding.lua); the plain toggle when that module is missing
local function openHelperSetup()
  local O = rawget(_G, 'ChaosHelperOnboarding')
  if not (O and O.open) then return false end
  local ok, done = pcall(O.open, { openHelper = true, hint = tr('Press Auto setup: your spells and potions go on hotkeys and the Helper casts them.') })
  return ok and done
end

function runWhere(where)
  if V.isHelper(where) and openHelperSetup() then return end
  local a = V.action(where)
  if not a then return end
  if a.call then
    if not callPath(a.call, a.args) then
      status(tr('That window is not available.'))
    end
  elseif a.map then
    markOnMap(a.map, a.label)
  end
end

-- ---------------------------------------------------------------- the Next Goals page
local function addSide(style, text, where)
  local w = g_ui.createWidget(style, panel.sideList)
  w:setText(text)
  if where and V.action(where) then
    w:setColor(kit('info', '#5c93d9'))
    w:setTooltip(tr('Click: %s', V.whereButton(where) or tr('Open')))
    w.onClick = function() runWhere(where) end
  end
  return w
end

local function drawSide()
  panel.sideList:destroyChildren()
  addSide('GoalSideTitle', tr('Gear path'))
  for _, g in ipairs(st.gear) do
    addSide('GoalSideLine', '- ' .. tostring(g.text or ''), g.where)
  end
  addSide('GoalSideTitle', tr('Where to hunt'))
  if #st.hunts > 0 then
    for _, h in ipairs(st.hunts) do
      addSide('GoalSideLine', '- ' .. V.huntLine(h), h.where)
    end
  else
    addSide('GoalSideLine', tr('- The hunting grounds near your temple (Bestiary: where each creature lives).'), st.here)
  end
  if #st.upcoming > 0 then
    addSide('GoalSideTitle', tr('Next unlocks'))
    for _, r in ipairs(st.upcoming) do
      local w = addSide('GoalSideLine', '- ' .. V.upcomingLine(r))
      w:setColor(kit('text.muted', '#9b8c77'))
      local hw = modules.game_howitworks
      if hw and hw.hasGoal and hw.hasGoal(r.key) then -- game_howitworks: click for the card
        w:setColor(kit('info', '#5c93d9'))
        w:setTooltip(tr('Click: How it works'))
        w.onClick = function() hw.showForGoal(r.key) end
      end
    end
  end
end

local function drawGoals()
  panel.goalList:destroyChildren()
  for _, r in ipairs(st.goals) do
    local row = g_ui.createWidget('GoalRow', panel.goalList)
    local v = V.goalRow(r)
    row.title:setText(v.title)
    row.title:setColor(v.color)
    row.why:setText(v.why)
    row.effort:setText(v.effort ~= '' and tr('Effort: %s', v.effort) or '')
    row.reward:setText(v.reward)
    row.bar:setPercent(v.percent)
    row.bar:setText(v.label)
    row.bar:setBackgroundColor(v.state == 'done' and kit('success', '#5fb35a') or kit('accent', '#ec8233'))
    if v.button then
      row.goButton:setText(v.button)
      row.goButton:setVisible(true)
      local where = r.where
      row.goButton.onClick = function() runWhere(where) end
    end
    -- game_howitworks: the ? button left of the go button (the title and why lines stop short of it), else bottom
    -- right with the reward line short of it (the reward ran under a ? there, UI tour: Next Goals)
    pcall(function()
      local how = modules.game_howitworks.attachGoal(row, r.key)
      if not how then return end
      if v.button then
        local m = V.helpMargin(8, how:getWidth())
        row.title:setMarginRight(m)
        row.why:setMarginRight(m)
      else
        row.reward:setMarginRight(26)
      end
    end)
  end
  local more = V.moreLine(st.header)
  if more ~= '' then
    local w = g_ui.createWidget('GoalSideLine', panel.goalList)
    w:setText(more)
    w:setColor(kit('text.muted', '#9b8c77'))
  end
end

function draw()
  if not panel then return end
  local h = st.header
  panel.bandLabel:setText(V.headerLine(h))
  panel.bandText:setText(h and h.band and tostring(h.band.text or '') or '')
  panel.bandBar:setPercent(V.bandPercent(h))
  panel.bandBar:setText(h and h.band and tr('Band %d of %d', tonumber(h.band.index) or 1, tonumber(h.band.count) or 1) or '')
  panel.summaryLabel:setText(V.summaryLine(h))
  panel.journeyButton:setVisible(h ~= nil and h.season ~= nil)
  panel.waitLabel:setVisible(h == nil)
  panel.waitIcon:setVisible(h == nil)
  drawGoals()
  drawSide()
end

function openJourney()
  local season = modules.game_season
  if not season then return end
  -- the season window opens when the server answers its "open" (game_season season.lua toggle)
  pcall(season.toggle)
  scheduleEvent(function() pcall(season.showTab, 'journey') end, 600)
end

-- ---------------------------------------------------------------- the tracker
local function trackerEnabled()
  return g_settings.getBoolean(SETTING_TRACKER, true)
end

-- the tracker's lines are 207 px wide (220 - the bullet): about 28 characters of the outline font each, 15 px a line.
-- Phone: 184 px wide. Rows at most and a "+N more" line (UI audit 2026-12-16: the desktop tracker listed every goal
-- down to the chat), a click on the title folds it, a drag moves it.
local TRACKER_DESKTOP = { chars = 28, line = 15, width = 220, rowGap = 3, titleH = 16, maxRows = 5 }
local TRACKER_PHONE = { chars = 23, line = 15, width = 184, rowGap = 3, titleH = 20, maxRows = 3 }

local function isPhone()
  local ok, m = pcall(function() return g_app.isMobile() end)
  return ok and m and true or false
end

local function trackerLook()
  return isPhone() and TRACKER_PHONE or TRACKER_DESKTOP
end

local function addTrackerRow(parent, text, look, color, onClick, tooltip)
  local w = g_ui.createWidget('GoalTrackerRow', parent)
  local wrapped, lines = V.wrapLine(text, look.chars)
  w.label:setText(wrapped)
  if color then w.label:setColor(color) end
  w.label:setHeight(lines * look.line)
  w:setHeight(lines * look.line + look.rowGap)
  w.onClick = onClick or function() show() end
  if tooltip and tooltip ~= '' then w:setTooltip(tooltip) end
  return w
end

-- right click on the title: what the text itself does not offer. The menu is the first click of "Skip main quest", the
-- option the second one.
local function trackerMenu(pos)
  local menu = g_ui.createWidget('PopupMenu')
  menu:setGameMenu(true)
  if #st.welcome > 0 then
    menu:addOption(tr('Chapters and steps'), function() openJournal('mainquest') end)
    if not st.welcomeNoSkip then
      menu:addOption(tr('Skip main quest'), function() send('welcomeSkip') end)
    end
  end
  menu:addOption(tr('Next Goals'), function() show() end)
  menu:addOption(tr('Hide quest tracker'), function() setTrackerEnabled(false) end)
  menu:display(pos)
end

-- Other HUDs that need the left edge hide the tracker while they show (setHiddenBy). V35, seen 2026-11-27: in a
-- dungeon run the kill counter (objectives, monsters alive, time left) sits bottom left above the chat and the tracker
-- half way down covered its objectives; in a run the counter is the goal, so the tracker steps aside until it ends.
-- The invasion HUD (game_invasion, key 'invasion') sits under the character plate where the tracker starts and was
-- covered the same way: the tracker steps aside while it shows.
local hiddenBy = {}
-- F46: the rows the tracker may show while it lacks room above the chat (nil: all); anchorTracker lowers it a row at a time
-- (V.fewerRows), new data and a change of the panels give every row back
local fitRows, shownRows = nil, 0

local function renderTracker()
  if not tracker then return end
  local shown = V.trackerShown(st, trackerEnabled(), g_game.isOnline(), hiddenBy)
  tracker:setVisible(shown)
  if not shown then return end
  local look = trackerLook()
  tracker:setWidth(look.width)
  tracker.title:setHeight(look.titleH)
  local folded = g_settings.getBoolean(SETTING_FOLDED, false)
  local hasWelcome = #st.welcome > 0
  local hasGoals, hasAsc, hasSq = #st.tracker > 0, #st.ascension > 0, #st.spellquest > 0
  local hasSide = #st.side > 0
  local head = V.headColor(st)
  tracker.title:setColor(kit(head[1], head[2]))
  if hasWelcome then
    tracker.title:setText(V.welcomeTitle(st, folded))
  elseif hasSide then
    tracker.title:setText(folded and tr('Side Quests (%d) +', #st.side) or tr('Side Quests'))
  elseif hasGoals then
    tracker.title:setText(folded and tr('Next Goals (%d) +', #st.tracker) or tr('Next Goals'))
  elseif hasAsc then
    tracker.title:setText(folded and tr('Ascension (%d) +', #st.ascension) or tr('Ascension'))
  else
    tracker.title:setText(folded and tr('Spell Quest (%d) +', #st.spellquest) or tr('Spell Quest'))
  end
  tracker.rows:destroyChildren()
  tracker.ascRows:destroyChildren()
  tracker.sqRows:destroyChildren()
  tracker.sideRows:destroyChildren()
  tracker.welcomeRows:destroyChildren()
  if tracker.moreLine then tracker.moreLine:destroy() tracker.moreLine = nil end
  local maxRows = look.maxRows
  if fitRows then maxRows = maxRows and math.min(maxRows, fitRows) or fitRows end
  local take, hidden, total = V.sectionRows(st, maxRows)
  shownRows = folded and 0 or total
  tracker.welcomeRows:setVisible(not folded)
  tracker.sideTitle:setVisible(hasWelcome and hasSide and not folded and take.side > 0)
  tracker.sideRows:setVisible(not folded)
  tracker.goalsTitle:setVisible((hasWelcome or hasSide) and hasGoals and not folded and take.tracker > 0)
  tracker.rows:setVisible(not folded)
  tracker.ascTitle:setVisible(hasAsc and (hasGoals or hasWelcome or hasSide) and not folded and take.ascension > 0)
  tracker.ascRows:setVisible(not folded)
  tracker.sqTitle:setVisible(hasSq and (hasGoals or hasAsc or hasWelcome or hasSide) and not folded and take.spellquest > 0)
  tracker.sqRows:setVisible(not folded)
  if folded then
    tracker.welcomeRows:setHeight(0)
    tracker.rows:setHeight(0)
    tracker.ascRows:setHeight(0)
    tracker.sqRows:setHeight(0)
    tracker.sideRows:setHeight(0)
    scheduleAnchor()
    return
  end
  for i, r in ipairs(st.welcome) do
    if i <= take.welcome then
      local text, pct, color = V.welcomeLine(r)
      local where = r.where
      local stepKey = r.key
      -- a click does the step's where and tells the server (the steps that only ask to see a window are marked by it)
      local click = V.action(where) and function()
        runWhere(where)
        sendData('mqGo', { step = stepKey })
      end or nil
      addTrackerRow(tracker.welcomeRows, text, look, pct == 100 and color or nil, click, type(r.hint) == 'string' and r.hint or nil)
    end
  end
  for i, r in ipairs(st.side) do
    if i <= take.side then
      local text, pct, color = V.ascensionLine(r)
      local where = r.where
      addTrackerRow(tracker.sideRows, text, look, pct == 100 and color or nil,
        V.action(where) and function() runWhere(where) end or nil, type(r.hint) == 'string' and r.hint or nil)
    end
  end
  for i, r in ipairs(st.spellquest) do
    if i <= take.spellquest then
      local text, pct, color = V.ascensionLine(r)
      addTrackerRow(tracker.sqRows, text, look, pct == 100 and color or nil)
    end
  end
  for i, r in ipairs(st.ascension) do
    if i <= take.ascension then
      local text, pct, color = V.ascensionLine(r)
      addTrackerRow(tracker.ascRows, text, look, pct == 100 and color or nil)
    end
  end
  for i, r in ipairs(st.tracker) do
    if i <= take.tracker then
      addTrackerRow(tracker.rows, (V.trackerLine(r)), look)
    end
  end
  if hidden > 0 then
    local l = g_ui.createWidget('UILabel', tracker)
    l:setFont('chaos-outline-11px')
    l:setMarginLeft(13)
    l:setColor(kit('text.muted', '#9b8c77'))
    l:setHeight(look.line + 2)
    l:setText(V.hiddenLine(hidden))
    l.onClick = function() show() end
    l:setPhantom(false)
    tracker.moreLine = l
  end
  scheduleAnchor()
end

function setTrackerEnabled(on)
  g_settings.set(SETTING_TRACKER, on and true or false)
  if panel and panel.trackerBox:isChecked() ~= (on and true or false) then
    panel.trackerBox:setChecked(on and true or false)
  end
  if on and #st.tracker == 0 and g_game.isOnline() then send('tracker') end
  renderTracker()
end

-- key: who asks ('dungeon'); on: hide the tracker while any key holds it. The player's own switch is not touched.
function setHiddenBy(key, on)
  hiddenBy[key] = on and true or nil
  renderTracker()
end

-- a phone hides the tracker while the floating chat is open (UI audit 2026-12-16)
function onChatChanged()
  local open = ChaosFloatChat and ChaosFloatChat.getRect and ChaosFloatChat.getRect() ~= nil
  local hide = V.hideForChat(isPhone(), open and true or false)
  if (hiddenBy.mobilechat == true) ~= hide then setHiddenBy('mobilechat', hide) end
end

-- game_floatchat may load after this module: subscribed at the init and again at each game start
chatSubscribed = false
function subscribeChat()
  if chatSubscribed or not (ChaosFloatChat and ChaosFloatChat.subscribe) then return end
  ChaosFloatChat.subscribe(onChatChanged)
  chatSubscribed = true
end

-- the menu card, the Quest Log's button (game_chaosdock toggleQuestTracker): true, the tracker took the press
function toggleTracker()
  setTrackerEnabled(not trackerEnabled())
  return true
end

function foldTracker()
  g_settings.set(SETTING_FOLDED, not g_settings.getBoolean(SETTING_FOLDED, false))
  renderTracker()
end

-- ---------------------------------------------------------------- the Journal (UI revamp batch 5, audit H1)
local PAGES = { 'goals', 'mainquest', 'board', 'bounty', 'tasks', 'quests' }
local HOW = { goals = 'goals', bounty = 'bounty' } -- the "?" card of a page (game_howitworks)
local OWN = { goals = true, mainquest = true, tasks = true, quests = true } -- pages this module draws
local pageHooks = {}
local pageWidgets, tabWidgets = {}, {}
local currentPage = 'goals'

local function validPage(key)
  for _, p in ipairs(PAGES) do if p == key then return key end end
  return nil
end

local function runHooks(key, name)
  for _, h in ipairs(pageHooks[key] or {}) do
    if type(h[name]) == 'function' then
      local ok, err = pcall(h[name])
      if not ok then g_logger.warning('[goals] page ' .. key .. ' ' .. name .. ': ' .. tostring(err)) end
    end
  end
end

-- the widget a module fills: the page of `key`
function journalPage(key)
  if not window then return nil end
  return validPage(key) and pageWidgets[key] or nil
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

-- the Journal is open (on the page `key` when given)
function isJournalOpen(key)
  if not window or not window:isVisible() then return false end
  return key == nil or currentPage == key
end

function getJournalPage()
  return currentPage
end

-- a page another module fills stays greyed out while that module is missing
local function pageReady(key)
  if OWN[key] then return true end
  local n = pageWidgets[key] and pageWidgets[key]:getChildCount()
  return type(n) == 'number' and n > 0
end

local function selectPage(key)
  if window:isVisible() and currentPage ~= key then runHooks(currentPage, 'onHide') end
  currentPage = key
  for _, p in ipairs(PAGES) do
    if pageWidgets[p] then pageWidgets[p]:setVisible(p == key) end
    local tab = tabWidgets[p]
    if tab then
      tab:setChecked(p == key)
      tab:setEnabled(pageReady(p))
    end
  end
  local how = modules.game_howitworks
  if how then
    if HOW[key] then pcall(how.attach, window, HOW[key]) else pcall(how.detach, window) end
  end
end

-- quiet: no onShow (the answer of a request opens the page, so it asks nothing again)
function openJournal(key, quiet)
  if not window or not g_game.isOnline() then return end
  key = validPage(key) or 'goals'
  if not pageReady(key) then key = 'goals' end
  selectPage(key)
  window:show()
  window:raise()
  window:focus()
  if not quiet then runHooks(key, 'onShow') end
end

function show()
  openJournal('goals')
end

function hide()
  if window and window:isVisible() then
    runHooks(currentPage, 'onHide')
    window:hide()
  end
end

function toggle()
  if not window then return end
  if isJournalOpen('goals') then hide() else show() end
end

function getWindow()
  return window
end

function showDockedPage(key)
  if not window or not g_game.isOnline() then return end
  key = validPage(key) or 'goals'
  if not pageReady(key) then key = 'goals' end
  selectPage(key)
  runHooks(key, 'onShow')
end

function setDocked(on)
  if not window then return end
  on = on == true
  local tabs = window:getChildById('journalTabs')
  local pages = window:getChildById('pages')
  if tabs then
    tabs:setVisible(not on)
    tabs:setHeight(on and 0 or (isPhone() and 36 or 28))
  end
  if pages then
    pages:setMarginTop(on and 0 or 8)
  end
end

-- the Kill Tasks and Quest Log pages open a window of their own: the hub menu runs its entry (client_chaos_topbar)
function runEntry(text)
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  local ok, done = false, false
  if api and type(api.run) == 'function' then ok, done = pcall(api.run, text) end
  if ok and done then
    hide()
    return
  end
  status(tr('That window is not available.'))
end

-- ---------------------------------------------------------------- protocol
local function onMessage(msg)
  if type(msg) ~= 'table' then return end
  if msg.action == 'goals' then
    V.onGoals(st, msg.data)
    if isJournalOpen('goals') then draw() end
  elseif msg.action == 'tracker' then
    V.onTracker(st, msg.data)
    fitRows = nil
    renderTracker()
  elseif msg.action == 'ascension' then
    V.onAscension(st, msg.data)
    fitRows = nil
    renderTracker()
  elseif msg.action == 'spellquest' then
    V.onSpellQuest(st, msg.data)
    fitRows = nil
    renderTracker()
  elseif msg.action == 'tales' then
    V.onSide(st, msg.data)
    fitRows = nil
    renderTracker()
  elseif msg.action == 'welcome' then
    V.onWelcome(st, msg.data)
    fitRows = nil
    renderTracker()
  elseif msg.action == 'mq' then
    V.onMQ(st, msg.data)
    if drawMainQuest then drawMainQuest() end
    -- the Quest Log lists the campaign too (base patch 0263)
    local ql = modules.game_questlog
    if ql and ql.refreshCampaign then pcall(ql.refreshCampaign) end
  elseif msg.action == 'done' then
    status(V.doneText(msg.data))
    local cs = modules.game_chaossound -- O238: the goal sound
    if cs and cs.onGoalDone then pcall(cs.onGoalDone) end
  end
end

-- the panel comes through Chaos.sendChunked: "S" first part, "P" a middle part, "E" the last; a single message is plain JSON
local function onExtendedOpcode(protocol, opcode, data)
  if type(data) ~= 'string' or data == '' then return end
  local head = data:sub(1, 1)
  if head == 'S' then
    buffer = data:sub(2)
    return
  elseif head == 'P' then
    buffer = buffer .. data:sub(2)
    return
  elseif head == 'E' then
    data = buffer .. data:sub(2)
    buffer = ''
  end
  local ok, msg = pcall(json.decode, data)
  if ok then onMessage(msg) end
end

local function addMenu()
  if menuAdded then return end
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.addEntry then
    local ok1 = pcall(api.addEntry, 'adventure',
      { text = 'Next Goals', icon = 'quests', modules = { 'game_goals' }, fns = { 'toggle' } })
    pcall(api.addEntry, 'adventure',
      { text = 'Main Quest', icon = 'quests', modules = { 'game_goals' }, fns = { 'toggleMainQuest' } })
    pcall(api.addEntry, 'adventure',
      { text = 'Goal Tracker', icon = 'quests', modules = { 'game_goals' }, fns = { 'toggleTracker' } })
    menuAdded = ok1
  end
end

local watchMinimap

-- the server sends the rows once, 2 s after the login: a client that missed them asks again
local ASK_ROWS_MS = 6000
local function askRows()
  if g_game.isOnline() and g_settings.getBoolean(SETTING_TRACKER, true) and #st.tracker == 0 then send('tracker') end
end

local function onGameStart()
  st = V.new()
  pcall(watchMinimap, true) -- it may load after this module
  buffer = ''
  addMenu()
  pcall(subscribeChat)
  pcall(onChatChanged)
  renderTracker()
  scheduleEvent(askRows, ASK_ROWS_MS)
  scheduleAnchor() -- the dragged place is per character
end

local function onGameEnd()
  hide()
  st = V.new()
  hiddenBy = {}
  renderTracker()
end

local EDGES = { left = AnchorLeft, right = AnchorRight, top = AnchorTop, verticalCenter = AnchorVerticalCenter }
local anchorEvent

local SETTING_POS = 'chaosGoalsTracker' -- g_settings node {[character name] = {x, y}}: where the player dragged the tracker
local dragOffset, dragStart, dragMoved

local function charName()
  local ok, p = pcall(function() return g_game.getLocalPlayer() end)
  local name = ok and p and p:getName() or ''
  return name
end

local function savedPos()
  local ok, node = pcall(g_settings.getNode, SETTING_POS)
  return V.savedPosition(ok and node or nil, charName())
end

local function savePos(x, y)
  local ok, node = pcall(g_settings.getNode, SETTING_POS)
  node = (ok and type(node) == 'table') and node or {}
  node[charName()] = { x = x, y = y }
  pcall(g_settings.setNode, SETTING_POS, node)
  pcall(g_settings.save)
end

local function setPos(root, x, y)
  tracker:breakAnchors()
  tracker:addAnchor(AnchorTop, 'parent', AnchorTop)
  tracker:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  x, y = V.clampPosition(x, y, tracker:getWidth(), tracker:getHeight(), root:getWidth(), root:getHeight())
  tracker:setMarginLeft(x)
  tracker:setMarginTop(y)
  return x, y
end

-- the top of the chat under the tracker's column (F46): the console (gameBottomPanel, lifted or not by game_chatpanel) and
-- the floating chat of the action bar layout (game_floatchat), where they overlap the tracker's x range; the map's bottom
-- edge when none does
local function chatTop(root, m)
  local y = m.y + m.height
  local x0 = tracker:getX()
  local x1 = x0 + tracker:getWidth()
  for _, w in ipairs({ root:getChildById('gameBottomPanel'), rootWidget:recursiveGetChildById('chaosFloatChat') }) do
    if w and w:isVisible() then
      local r = w:getRect()
      if r.height > 0 and r.x < x1 and r.x + r.width > x0 and r.y < y then y = r.y end
    end
  end
  return y
end

-- The tracker sits at the left edge of the map, half way down until the player drags it. Anchors are dropped and set
-- again, so after the side panels changed (Options > Interface > Show Left Horizontal Panel adds a left panel, hiding
-- it leaves one) an undragged tracker is back at its corner. A dragged place is kept per character (top left corner in
-- the root panel) and clamped inside the screen.
local function anchorTracker()
  if not tracker or tracker:isDestroyed() or dragOffset then return end
  local root = modules.game_interface.getRootPanel()
  if not root then return end
  local x, y = savedPos()
  if x then
    setPos(root, x, y)
    return
  end
  -- docked under the minimap while it floats over the map and the side dock is closed (UI audit 2026-12-16); also while
  -- the hub menu hides the minimap, so the text does not jump to the other side and back (2026-12-23)
  local map0 = root:getChildById('gameMapPanel')
  local mm = modules.game_minimap
  local mini = mm and rawget(mm, 'minimapWindow')
  local dockModule = modules.game_chaosdock
  local dock = dockModule and rawget(dockModule, 'ChaosDock')
  local dockOpen = dock and dock.isOpen and dock.isOpen()
  if map0 and mini and not mini:isDestroyed() and not dockOpen then
    local m0 = map0:getRect()
    local others = dock and dock.liftedRects and dock.liftedRects() or nil
    -- left of the fixed side panel (game_sidepanel, O1199), which stands under the minimap
    local side = modules.game_sidepanel
    local at = side and side.dockRect and side.dockRect(mini:getRect()) or mini:getRect()
    local dx, dy = V.trackerDock(m0, at, tracker:getWidth(), tracker:getHeight(), 8, m0.y + m0.height - 120,
      others)
    if dx then
      tracker:breakAnchors()
      tracker:addAnchor(AnchorTop, 'parent', AnchorTop)
      tracker:addAnchor(AnchorLeft, 'parent', AnchorLeft)
      tracker:setMarginLeft(dx)
      tracker:setMarginTop(dy)
      return
    end
  end
  tracker:breakAnchors()
  for _, a in ipairs(V.trackerAnchors(root:getChildById('gameLeftPanels') ~= nil)) do
    tracker:addAnchor(EDGES[a[1]], a[2], EDGES[a[3]])
  end
  tracker:setMarginLeft(10)
  tracker:setMarginTop(0)
  -- a tall tracker: under the character plate and the buff bar instead of over them (V38), and above the chat (F46)
  local map = root:getChildById('gameMapPanel')
  if not map then return end
  local m = map:getRect()
  local minY
  local plate = rootWidget:recursiveGetChildById('chaosHud')
  if plate and plate:isVisible() then
    local r = plate:getRect()
    minY = r.y + r.height
    local buffs = rootWidget:recursiveGetChildById('buffBar')
    if buffs and buffs:isVisible() then
      local b = buffs:getRect()
      minY = math.max(minY, b.y + b.height)
    end
    minY = minY + 8
  end
  local maxY = chatTop(root, m) - 8
  local top, over = V.trackerPlace(m.y, m.height, tracker:getHeight(), minY, maxY)
  if top then
    tracker:breakAnchors()
    local a = V.trackerAnchors(root:getChildById('gameLeftPanels') ~= nil)[1]
    tracker:addAnchor(EDGES[a[1]], a[2], EDGES[a[3]])
    tracker:addAnchor(AnchorTop, 'gameMapPanel', AnchorTop)
    tracker:setMarginTop(top)
  end
  -- still no room between the plate and the chat: a row fewer (and "+N more"), placed again once its height follows
  local fewer = over > 0 and V.fewerRows(shownRows) or nil
  if fewer then
    fitRows = fewer
    renderTracker()
  end
end

-- called on every geometry change of the panels it hangs on, one pass per frame at most
function scheduleAnchor()
  if anchorEvent then return end
  anchorEvent = addEvent(function()
    anchorEvent = nil
    anchorTracker()
  end)
end

-- the side panels or the map changed: every row back (the room may have grown), then placed again (F46)
local function onPanelsChanged()
  if fitRows then
    fitRows = nil
    renderTracker()
  else
    scheduleAnchor()
  end
end

-- game_chaosdock: a window it lifts under the minimap (Party, VIP List, Battle List) opened, closed, moved or grew
function placeTracker()
  if tracker and not tracker:isDestroyed() then onPanelsChanged() end
end

-- the minimap opened, closed, moved or grew (the hub menu and the dock cover it for a while): under it again
local watchedMap
function watchMinimap(connectIt)
  local mm = modules.game_minimap
  local w = connectIt and mm and rawget(mm, 'minimapWindow') or nil
  if w == watchedMap then return end
  local hooks = { onVisibilityChange = scheduleAnchor, onGeometryChange = scheduleAnchor }
  if watchedMap and not watchedMap:isDestroyed() then disconnect(watchedMap, hooks) end
  watchedMap = w
  if not w then return end
  if w.insertLuaCall then pcall(w.insertLuaCall, w, 'onGeometryChange') end
  connect(w, hooks)
end

local function watchGeometry(connectIt)
  watchMinimap(connectIt)
  local root = modules.game_interface.getRootPanel()
  for _, id in ipairs({ 'gameLeftPanels', 'gameMapPanel', 'horizontalLeftPanel' }) do
    local w = root and root:recursiveGetChildById(id)
    if w then
      if connectIt then
        if w.insertLuaCall then w:insertLuaCall('onGeometryChange') end
        connect(w, { onGeometryChange = onPanelsChanged })
      else
        disconnect(w, { onGeometryChange = onPanelsChanged })
      end
    end
  end
end

-- the title is the handle: a click folds, a drag moves (the position is saved per character)
local function onTitlePress(w, pos, button)
  if button == MouseRightButton then
    trackerMenu(pos)
    return true
  end
  if button ~= MouseLeftButton then return false end
  dragStart = { x = pos.x, y = pos.y }
  dragOffset = { x = pos.x - tracker:getX(), y = pos.y - tracker:getY() }
  dragMoved = false
  w:grabMouse()
  return true
end

local function onTitleMove(w, pos)
  if not dragOffset then return false end
  if not dragMoved and not V.isDrag(pos.x - dragStart.x, pos.y - dragStart.y) then return true end
  dragMoved = true
  local root = tracker:getParent()
  local keep = dragOffset
  dragOffset = nil -- setPos re-anchors; the guard is for anchorTracker only
  setPos(root, pos.x - keep.x - root:getX(), pos.y - keep.y - root:getY())
  dragOffset = keep
  return true
end

local function onTitleRelease(w)
  if not dragOffset then return false end
  w:ungrabMouse()
  local moved = dragMoved
  dragOffset, dragStart, dragMoved = nil, nil, false
  if moved then
    local root = tracker:getParent()
    savePos(tracker:getX() - root:getX(), tracker:getY() - root:getY())
    scheduleAnchor()
  else
    foldTracker()
  end
  return true
end

function init()
  window = g_ui.displayUI('goals')
  window:hide()
  for _, p in ipairs(PAGES) do
    pageWidgets[p] = window:recursiveGetChildById(p .. 'Page')
    tabWidgets[p] = window:recursiveGetChildById(p .. 'Tab')
  end
  panel = g_ui.createWidget('GoalsPanel', pageWidgets.goals)
  panel.trackerBox:setChecked(trackerEnabled())
  registerPage('goals', { onShow = function() draw() send('open') end,
    onHide = function() if g_game.isOnline() then send('close') end end })
  if initMainQuest then initMainQuest(pageWidgets.mainquest) end
  selectPage('goals') -- also the "?" card (game_howitworks) of the page

  -- the map panel runs under the side panels and the chat: anchor to what is really visible
  local root = modules.game_interface.getRootPanel()
  tracker = g_ui.loadUI('tracker', root)
  tracker:hide()
  tracker.title.onMousePress = onTitlePress
  tracker.title.onMouseMove = onTitleMove
  tracker.title.onMouseRelease = onTitleRelease
  -- the tracker's height follows its rows a frame after renderTracker: a new height places it again (only a new
  -- height, so the re-anchoring itself starts no loop; V38, a tall tracker under the character plate)
  tracker.onGeometryChange = function(w, oldRect, newRect)
    if oldRect and newRect and oldRect.height ~= newRect.height then scheduleAnchor() end
  end
  anchorTracker()
  watchGeometry(true)
  subscribeChat()

  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  if terminateMainQuest then terminateMainQuest() end
  if anchorEvent then removeEvent(anchorEvent); anchorEvent = nil end
  pcall(watchGeometry, false)
  if chatSubscribed and ChaosFloatChat and ChaosFloatChat.unsubscribe then ChaosFloatChat.unsubscribe(onChatChanged) end
  chatSubscribed = false
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  if window then
    window:destroy()
    window = nil
  end
  panel = nil
  pageWidgets, tabWidgets, pageHooks = {}, {}, {}
  if tracker then
    tracker:destroy()
    tracker = nil
  end
end
