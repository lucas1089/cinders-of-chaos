-- Leaderboards window: weekly boards (World Boss, Bounty Hunter, Rifts) with last week's title holders, the all-time
-- class ladder, the player's own rank and the time to the weekly reset.
-- Layout (owner 2026-12-08: "na leaderboard, deixe as classes em dropdown. e arranje como na figura"): the podium of the
-- top 3 (1st in the middle), the filter row (Category and Class dropdowns, Season and Records), the search row, the
-- table (#, Name, value, Class, Guild), Refresh / the pager / Close. The Class dropdown is a tree (classpick.lua): "All",
-- each base class as a header (its whole class line) and its ascended classes under it.
-- Server: server/data/scripts/chaos/leaderboard.lua, extended opcode 229 (JSON {action, data}).
--   server -> client  meta {open, boards = [{key, name, weekly, value, count, title, info, byClass, format}],
--                           groups = [{key, name, base}], ownGroup}
--                     (byClass: the Class dropdown works on a weekly board, "All" first; format "time": values in seconds,
--                      shown m:ss; base: the class line of a group)
--                     board {key, group, week, resetIn, rows = [{rank, name, value, count, level, vocation, title, guild}],
--                            own = {rank, value, count} | nil, champions = [{rank, rankName, name, value, title}], total,
--                            page, pages, podium, found, notFound}
--   client -> server  open | get {board, group, page, find}   group: a class key, "L<base>" (a class line) or "all"
-- Records view (server records.lua, the same opcode; recordsview.lua holds the pure parts):
--   server -> client  rcat {cat, boards} (parts of the meta), rmeta {categories, periods, groups, parts, season, badge},
--                     rboard {board, variant, size, period, group, rows, own, total, record, resetIn, seasonName},
--                     rfirsts {season, seasonName, rows = [{target, board, name, members, at, value, format}]}
--                     rmine {rows = [{key, name, value}]}   the own personal records (O260), the tab "My Records"
--   client -> server  rmeta | rget {board, variant, size, period, group} | rfirsts | rmine
-- The top menu (Social > Leaderboards) calls toggle().
-- The weekly boards are a dropdown sorted by the name shown (boardpick.lua); the board chosen is kept per character in
-- g_settings (node BoardPick.SETTINGS) and asked for when the window opens (World Boss when none is kept).

local OPCODE = 229
-- the first three places: kit tokens rank.gold / rank.silver / rank.bronze (UI revamp batch 9)
local RANK_COLOR = { '#e8b84a', '#a8b4c8', '#c87a3a' }
local ROW_BG, ROW_ALT = '#26201b', '#2a231d'

local window
local meta             -- last meta received
local current          -- last board received
local boardAt = 0      -- g_clock.seconds() when it arrived
local selected         -- board key shown
local selectedGroup    -- class dropdown key on the ladder (a class key, "L<base>" or "all")
local classGroup       -- class dropdown key of the weekly boards with classes (byClass); nil = every class
local page = 1         -- page shown (server pages, cfg.rows a page)
local pages = 1
local tabs, groupTabs = {}, {} -- the Records view's category and board tabs
local boardOptions = {}        -- the dropdown's options (BoardPick.options)
local comboFilling = false     -- true while a dropdown is set from code (no request, nothing saved)
local tickEvent
local refreshAsked = false
local seasonView = false -- the Season toggle (server season.lua): only the running season's characters
local seasonMode = 'all' -- its mode tab (server season_modes.lua): all | standard | ssf | hc | hcssf | fallen
local modeTabs = {}
local classRows = {}     -- the Class dropdown's rows (ClassPick.rows)
local popup, catcher     -- the Class dropdown's list while open
local rowWidgets = {}    -- the table rows shown, in order
local selectedName       -- the name of the row picked (click or search)
-- Records view
local recordsMode = false
local rparts            -- meta parts received (RecordsView.addPart)
local rmeta             -- the joined meta (RecordsView.finish)
local rcat              -- category shown
local rboard            -- board key shown
local rsel = {}         -- filters: period, variant, size, group
local rcurrent          -- last rboard / rfirsts received
local rAt = 0
local requestRecord     -- the Records view's request (defined with the view)

-- ---------------------------------------------------------------- helpers
local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if action == 'get' and seasonView then
    data = data or {}
    data.season = true
    if seasonMode ~= 'all' then data.mode = seasonMode end
  end
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function list(value)
  local out = {}
  if type(value) == 'table' then
    for _, v in ipairs(value) do out[#out + 1] = v end
  end
  return out
end

-- the rows of a server list; an entry that is no table is left out (game_chaosguard/opcode_fuzz_test.lua)
local function rowsOf(value)
  local out = {}
  if type(value) == 'table' then
    for _, v in ipairs(value) do
      if type(v) == 'table' then out[#out + 1] = v end
    end
  end
  return out
end

local function short(n)
  n = tonumber(n) or 0
  if formatShortNumber then return formatShortNumber(n) end
  return tostring(n)
end

local function exact(n)
  n = tonumber(n) or 0
  return comma_value and comma_value(n) or tostring(n)
end

local function text(v)
  if type(v) == 'string' then return v end
  if type(v) == 'number' then return tostring(v) end
  return ''
end

local function formatTime(seconds)
  seconds = math.max(0, math.floor(seconds))
  local d = math.floor(seconds / 86400)
  local h = math.floor((seconds % 86400) / 3600)
  local m = math.floor((seconds % 3600) / 60)
  local s = seconds % 60
  if d > 0 then return string.format('%dd %02dh %02dm', d, h, m) end
  return string.format('%dh %02dm %02ds', h, m, s)
end

-- a board value as shown: m:ss for the time boards, else short (or exact) numbers
local function valueText(v, b, exactly)
  local t = TabRows and TabRows.valueText and TabRows.valueText(v, b and b.format)
  if t then return t end
  return exactly and exact(v) or short(v)
end

local function boardMeta(key)
  for _, b in ipairs(rowsOf(meta and meta.boards)) do
    if b.key == key then return b end
  end
  return nil
end

-- the board shown is the class ladder (not weekly)
local function isLadder()
  local b = selected and boardMeta(selected)
  return b ~= nil and not b.weekly
end

-- the Class dropdown works on the board shown: the ladder, a weekly board with classes, a Records board with classes
local function classEnabled()
  if recordsMode then
    local b = rmeta and rboard and RecordsView.board(rmeta, rboard)
    return b ~= nil and b.byClass and true or false
  end
  local b = selected and boardMeta(selected)
  return b ~= nil and (not b.weekly or b.byClass) and true or false
end

-- the dropdown key of the board shown
local function currentClassKey()
  if recordsMode then return rsel.group or ClassPick.ALL end
  if isLadder() then return selectedGroup or ClassPick.ALL end
  return classGroup or ClassPick.ALL
end

-- the group to ask for with the board shown
local function currentGroup()
  local b = selected and boardMeta(selected)
  if b and b.weekly then
    return b.byClass and ClassPick.request(classGroup, false) or nil
  end
  return ClassPick.request(selectedGroup, true)
end

local function groupName(key)
  local r = ClassPick.find(classRows, key)
  if r then return r.text end
  for _, g in ipairs(rowsOf(meta and meta.groups)) do
    if g.key == key then return text(g.name) end
  end
  return '?'
end

local function ordinal(n)
  local s = ({ 'st', 'nd', 'rd' })[n] or 'th'
  return tostring(n) .. s
end

local function ownName()
  local player = g_game.getLocalPlayer()
  return player and player:getName() or nil
end

-- ---------------------------------------------------------------- the board kept per character
local function characterName()
  local ok, name = pcall(function() return g_game.getCharacterName() end)
  return ok and name or nil
end

local function settingsNode()
  local ok, node = pcall(g_settings.getNode, BoardPick.SETTINGS)
  return (ok and type(node) == 'table') and node or {}
end

local function savedBoard()
  return BoardPick.saved(settingsNode(), characterName())
end

local function rememberBoard(key)
  local name = characterName()
  if not name or key == nil then return end
  pcall(g_settings.setNode, BoardPick.SETTINGS, BoardPick.remember(settingsNode(), name, key))
end

-- ---------------------------------------------------------------- the Class dropdown
local function syncClassCombo()
  if not window then return end
  local combo = window.classCombo
  combo:setText(ClassPick.label(classRows, currentClassKey()))
  local on = classEnabled()
  combo:setEnabled(on)
  combo:setTooltip(on and tr('Choose a class line (every class of it) or one class.') or tr('This board ranks every class together.'))
end

local function buildClassRows()
  local groups = recordsMode and rmeta and rmeta.groups or (meta and meta.groups)
  classRows = ClassPick.rows(rowsOf(groups), tr('All'))
  syncClassCombo()
end

function closeClassPopup()
  if catcher then
    local c = catcher
    catcher = nil
    c:destroy()
  end
  if popup then
    local p = popup
    popup = nil
    p:destroy()
  end
  if window and window:isVisible() then window.classCombo:setOn(false) end
end

-- a class chosen: the board again, from page 1
local function chooseClass(key)
  closeClassPopup()
  if recordsMode then
    rsel.group = key ~= ClassPick.ALL and key or nil
    syncClassCombo()
    if requestRecord then requestRecord() end
    return
  end
  if isLadder() then
    selectedGroup = key
  else
    classGroup = key ~= ClassPick.ALL and key or nil
  end
  page = 1
  syncClassCombo()
  send('get', { board = selected, group = currentGroup(), page = 1 })
end

local function popupRowHeight()
  return (g_platform and g_platform.isMobile and g_platform.isMobile()) and 32 or 22
end

function toggleClassPopup()
  if popup then
    closeClassPopup()
    return
  end
  if not window or not classEnabled() or #classRows == 0 then return end
  local root = rootWidget
  catcher = g_ui.createWidget('LeaderboardPopupCatcher', root)
  catcher.onMousePress = function() closeClassPopup() return true end
  catcher.onKeyPress = function(_, keyCode)
    if keyCode == KeyEscape then closeClassPopup() return true end
    return false
  end
  popup = g_ui.createWidget('LeaderboardClassPopup', root)
  local chosen = currentClassKey()
  local rh = popupRowHeight()
  local chosenRow
  for _, r in ipairs(classRows) do
    local row = g_ui.createWidget('LeaderboardClassRow', popup.list)
    row:setHeight(rh)
    row.label:setText(r.text)
    if r.depth > 0 then
      -- the tree connector: the stem from the header down (to the middle on the last row), the tick to the name
      row.stem:setVisible(true)
      row.tick:setVisible(true)
      if r.last then row.stem:setMarginBottom(math.floor(rh / 2)) end
      row.label:setMarginLeft(28)
      row.label:setColor('#b5a68e')
    elseif r.kind == 'line' then
      row.label:setColor('#e3c04f')
    end
    local isChosen = tostring(r.key) == tostring(chosen)
    row:setChecked(isChosen)
    row.selectionLine:setVisible(isChosen)
    if isChosen then
      row.label:setColor('#ec8233')
      chosenRow = row
    end
    local key = r.key
    row.onClick = function() chooseClass(key) end
  end
  local combo = window.classCombo
  local pos = combo:getPosition()
  local rootSize = root:getSize()
  local w = math.max(combo:getWidth(), 200)
  local h = ClassPick.popupHeight(#classRows, rh, math.min(330, math.floor(rootSize.height * 0.6)), 6)
  popup:setSize({ width = w, height = h })
  local x, y = ClassPick.popupPos(pos.x, pos.y, combo:getWidth(), combo:getHeight(), w, h, rootSize.width, rootSize.height)
  popup:setPosition({ x = x, y = y })
  popup:raise()
  combo:setOn(true)
  catcher:focus()
  if chosenRow then
    scheduleEvent(function() if popup and popup.list then pcall(function() popup.list:ensureChildVisible(chosenRow) end) end end, 20)
  end
end

-- Escape: the class list first, then the window
function onEscape()
  if popup then
    closeClassPopup()
    return
  end
  hide()
end

-- ---------------------------------------------------------------- podium
local PODIUM_IDS = { 'first', 'second', 'third' }

local function showPodium(entries, b, format)
  for place, id in ipairs(PODIUM_IDS) do
    local card = window.podium[id]
    local r = entries[place]
    local view = ClassPick.podiumCard(r)
    card.place:setText(tostring(place))
    card.place:setColor(view.empty and '#9b8c77' or RANK_COLOR[place]) -- text.muted on an open place
    card.name:setVisible(not view.empty)
    card.guild:setVisible(not view.empty)
    card.openPlace:setVisible(view.empty)
    if not view.empty then
      card.name:setText(text(view.name))
      card.name:setColor(place == 1 and RANK_COLOR[1] or '#f0e4d0')
      card.guild:setText(view.guild and text(view.guild) or tr('No guild'))
      local value = format and format(r) or ''
      card:setTooltip(value ~= '' and string.format('%s  -  %s', text(r.name), value) or text(r.name))
    else
      card.openPlace:setText(tr(view.text))
      card.name:setText('')
      card.guild:setText('')
      card:setTooltip('')
    end
  end
end

-- ---------------------------------------------------------------- rows
local function selectRow(row)
  local kit = rawget(_G, 'ChaosKit')
  local selected = kit and kit.color('surface.active', '#332b23') or '#332b23'
  for i, w in ipairs(rowWidgets) do
    local on = w == row
    w.mark:setVisible(on)
    w:setBackgroundColor(on and selected or (i % 2 == 0 and ROW_ALT or ROW_BG))
  end
  selectedName = row and row.lbName or nil
end

local function addRow(rank, name, title, value, cls, guild, tooltip, own)
  local row = g_ui.createWidget('LeaderboardRow', window.rowList)
  rowWidgets[#rowWidgets + 1] = row
  row.lbName = name
  row.rank:setText('#' .. rank)
  if RANK_COLOR[rank] then row.rank:setColor(RANK_COLOR[rank]) end
  row.name:setText(name or '?')
  row.title:setText(title or '')
  row.value:setText(value or '')
  row.cls:setText(cls or '')
  row.guild:setText(guild or '')
  if tooltip then row:setTooltip(tooltip) end
  if own then row.name:setColor('#e3c04f') end
  row:setBackgroundColor(#rowWidgets % 2 == 0 and ROW_ALT or ROW_BG)
  row.onClick = function(w) selectRow(w) end
  return row
end

local function createRow(r, b, own)
  local rank = tonumber(r.rank) or 0
  local value, cls, tip
  if b.weekly then
    value = valueText(r.value, b)
    tip = valueText(r.value, b, true) .. ' ' .. tr(text(b.value)):lower()
    if b.count then tip = tip .. string.format('  -  %s: %s', tr(text(b.count)), exact(r.count)) end
  else
    value = tostring(tonumber(r.level or r.value) or 0)
  end
  cls = text(r.vocation)
  local row = addRow(rank, text(r.name), text(r.title), value, cls, text(r.guild), nil, own and r.name == own)
  if tip then row.value:setTooltip(tip) end
  -- a fallen Hardcore character: the skull, the fall in the tooltip
  local fallen = type(r.fallen) == 'table' and r.fallen or nil
  row.fallen:setVisible(fallen ~= nil)
  row.fallen:setWidth(fallen and 14 or 0)
  row.fallen:setMarginLeft(fallen and 4 or 0)
  if fallen then
    local ftip = tr('Fallen in Hardcore at level %d (%s).', tonumber(fallen.level) or 0, text(fallen.cause))
    row.fallen:setTooltip(ftip)
    row:setTooltip(ftip)
    row.name:setColor('#9b8c77')
  end
  return row
end

local function clearRows()
  window.rowList:destroyChildren()
  rowWidgets = {}
end

-- the row named (search or the row picked before) selected and scrolled into view
local function reselect(name)
  if not name then return end
  local names = {}
  for i, w in ipairs(rowWidgets) do names[i] = { name = w.lbName } end
  local i = ClassPick.findName(names, name)
  if i then
    selectRow(rowWidgets[i])
    local row = rowWidgets[i]
    scheduleEvent(function() if window and row then pcall(function() window.rowList:ensureChildVisible(row) end) end end, 20)
  end
  return i ~= nil
end

-- ---------------------------------------------------------------- pager
local function syncPager()
  page, pages = ClassPick.pages(page, pages)
  local state = ClassPick.pager(page, pages)
  local hasResults = #rowWidgets > 0 or pages > 1
  window.firstButton:setVisible(hasResults)
  window.prevButton:setVisible(hasResults)
  window.nextButton:setVisible(hasResults)
  window.lastButton:setVisible(hasResults)
  window.pageCombo:setVisible(hasResults)
  window.firstButton:setEnabled(state.first)
  window.prevButton:setEnabled(state.prev)
  window.nextButton:setEnabled(state.next)
  window.lastButton:setEnabled(state.last)
  local combo = window.pageCombo
  comboFilling = true
  combo:clearOptions()
  for _, p in ipairs(ClassPick.pickerPages(page, pages)) do combo:addOption(ClassPick.pageText(p, pages), p) end
  pcall(function() combo:setCurrentOptionByData(page, true) end)
  combo:setText(ClassPick.pageText(page, pages))
  combo:setEnabled(pages > 1)
  comboFilling = false
end

local function askPage(p)
  if recordsMode or p == page then return end
  page = p
  send('get', { board = selected, group = currentGroup(), page = p })
end

function goPage(button)
  askPage(ClassPick.go(button, page, pages))
end

local function onPageChosen(_, _, p)
  if comboFilling then return end
  p = tonumber(p)
  if p then askPage(p) end
end

-- ---------------------------------------------------------------- timer
local function updateTimer()
  if not window then return end
  if recordsMode then
    local left = rcurrent and tonumber(rcurrent.resetIn)
    window.timerLabel:setText(left and tr('Weekly reset in %s', formatTime(left - (g_clock.seconds() - rAt))) or '')
    return
  end
  if not current then return end
  local left = (tonumber(current.resetIn) or 0) - (g_clock.seconds() - boardAt)
  window.timerLabel:setText(tr('Weekly reset in %s', formatTime(left)))
  window.timerLabel:setTooltip(tr('The weekly boards reset every Monday at 06:00 server time.'))
  if left <= 0 and not refreshAsked and window:isVisible() then
    refreshAsked = true
    scheduleEvent(function() send('get', { board = selected, group = currentGroup(), page = page }) end, 5000)
  end
end

local function tick()
  tickEvent = nil
  if not window then return end
  updateTimer()
  tickEvent = scheduleEvent(tick, 1000)
end

-- the board's or category's sentence and its second line; the tooltip keeps all of it and what the top 3 get
local function setInfo(line1, line2, extra)
  line1, line2 = line1 or '', line2 or ''
  local shown = line2 ~= '' and (line1 ~= '' and line1 .. '\n' .. line2 or line2) or line1
  window.infoLabel:setText(shown)
  window.infoLabel:setTooltip(extra and extra ~= '' and (shown .. '\n' .. extra) or shown)
end

local function showBoard()
  if not window or not current then return end
  local b = boardMeta(current.key) or { key = current.key, name = current.key, weekly = true }
  clearRows()
  local me = ownName()
  local rows = rowsOf(current.rows)
  for _, r in ipairs(rows) do createRow(r, b, me) end
  page, pages = ClassPick.pages(current.page, current.pages)
  syncPager()

  window.header.value:setText(tr(text(b.value)) ~= '' and tr(text(b.value)) or tr('Value'))
  window.header.cls:setText(tr('Class'))
  window.header.guild:setText(tr('Guild'))

  showPodium(ClassPick.podium(current.podium, rows, page), b, function(r)
    if b.weekly then return valueText(r.value, b, true) .. ' ' .. tr(text(b.value)):lower() end
    return tr('level %d', tonumber(r.level or r.value) or 0)
  end)

  -- last week's title holders (weekly boards) / the class shown (ladder)
  local line2, hint = '', nil
  if b.weekly then
    local champions = rowsOf(current.champions)
    local head
    if b.classAwards then
      -- ranked per class (server weekly_class.lua, O409), paid per class line (O778): last week's podium of the line of
      -- the class shown (championGroup is the line's base class)
      local line = groupName(ClassPick.lineKey(current.championGroup))
      head = tr('%s line, last week:', line ~= '?' and line or groupName(current.championGroup))
    else
      head = tr('%s holders:', text(b.title))
    end
    if #champions == 0 then
      line2 = b.classAwards and tr('Nobody yet: the podium of every class line is rewarded on Monday.')
        or tr('Nobody yet: the top 3 of this week get the title on Monday.')
    else
      local parts = {}
      for _, c in ipairs(champions) do
        parts[#parts + 1] = (text(c.rankName) ~= '' and text(c.rankName) or ordinal(tonumber(c.rank) or 0)) .. ' ' .. text(c.name)
      end
      line2 = head .. '  ' .. table.concat(parts, '   ')
    end
    local h, arg = BoardPick.hint(b) -- V41: per kind of award, never an empty title
    hint = arg and tr(h, arg) or tr(h)
  else
    local pick = ClassPick.find(classRows, currentClassKey())
    if pick and pick.kind == 'line' then
      line2 = tr('Every class of the %s line counts. Updated every few minutes.', pick.text)
    elseif pick and pick.kind == 'class' then
      line2 = tr('Highest level of the %s class, all time. Updated every few minutes.', pick.text)
    else
      line2 = tr('Highest level of every class, all time. Updated every few minutes.')
    end
    hint = tr('Levels are read from the saved characters.')
  end
  local season = type(current.season) == 'table' and current.season or nil
  if season then
    line2 = season.modeName and tr('%s %s: %s', text(season.name), text(season.tag), text(season.modeName))
      or tr('%s %s: season characters only', text(season.name), text(season.tag))
    if season.mode == 'fallen' then
      line2 = tr('Hardcore characters that died, highest level first, with what killed them.')
    end
  end
  setInfo(tr(text(b.info)), line2, hint)

  window.emptyText:setText(b.weekly and tr('No scores on this board yet this week.') or tr('No characters of this class yet.'))
  window.emptyText:setVisible(#rows == 0)

  local own = type(current.own) == 'table' and current.own or nil
  local ownText
  if own then
    if b.weekly then
      ownText = tr('Your rank: #%d of %d   -   %s: %s', tonumber(own.rank) or 0, tonumber(current.total) or 0,
        tr(text(b.value)) ~= '' and tr(text(b.value)) or tr('Score'), valueText(own.value, b, true))
      if b.count then ownText = ownText .. string.format('   -   %s: %s', text(b.count), exact(own.count)) end
    else
      ownText = tr('Your rank: #%d   -   level %d', tonumber(own.rank) or 0, tonumber(own.value) or 0)
    end
  else
    local tab = type(current.season) == 'table' and current.season.mode or nil
    ownText = tab and tr('This character is not on this tab.')
      or (b.weekly and tr('You have no score on this board this week.') or tr('Your class is not on this ladder.'))
  end
  window.ownLabel:setText(ownText)
  window.ownLabel:setTooltip(hint or '')

  -- a search: its row picked, or a word that it is not on the board
  if type(current.found) == 'string' then
    selectedName = current.found
  elseif type(current.notFound) == 'string' then
    window.ownLabel:setText(tr('%s is not on this board.', current.notFound))
    selectedName = nil
  end
  reselect(selectedName)
  updateTimer()
end

-- the tabs of `items` ({text, tooltip, onClick, checked}) in rows inside container (tabrows.lua), each as wide as its
-- label in the tab's font; returns the tab widgets in order and sets the container's height
local TAB_GAP, ROW_GAP = 4, 3

local function buildTabRows(container, style, items, maxWidth)
  container:destroyChildren()
  local avail = container:getWidth()
  if avail <= 0 then avail = window:getWidth() - window:getPaddingLeft() - window:getPaddingRight() end
  local probe = g_ui.createWidget(style, container)
  local rowHeight = probe:getHeight()
  local pad = probe:getPaddingLeft() + probe:getPaddingRight() + 8
  local widths = {}
  for i, item in ipairs(items) do
    probe:setText(item.text)
    widths[i] = probe:getTextSize().width + pad
  end
  probe:destroy()
  local out = {}
  local rows = TabRows.layout(widths, avail, TAB_GAP, maxWidth)
  for _, cells in ipairs(rows) do
    local row = g_ui.createWidget('LeaderboardTabRow', container)
    row:setHeight(rowHeight)
    for k, cell in ipairs(cells) do
      local item = items[cell.index]
      local tab = g_ui.createWidget(style, row)
      tab:setWidth(cell.width)
      tab:setHeight(rowHeight)
      tab:setMarginRight(k < #cells and TAB_GAP or 0)
      tab:setText(item.text)
      if item.tooltip then tab:setTooltip(item.tooltip) end
      tab:setChecked(item.checked and true or false)
      tab.onClick = item.onClick
      out[cell.index] = tab
    end
  end
  container:setHeight(math.max(1, #rows) * rowHeight + math.max(0, #rows - 1) * ROW_GAP)
  return out
end

local function hideBox(box)
  box:destroyChildren()
  box:setVisible(false)
  box:setHeight(0)
  box:setMarginTop(0)
end

-- the mode tabs of the Season view (meta.season.modes), shown while the Season toggle is on
local function buildModeTabs()
  modeTabs = {}
  local season = meta and type(meta.season) == 'table' and meta.season or nil
  local modes = season and rowsOf(season.modes) or {}
  local visible = seasonView and #modes > 0 and not recordsMode
  if not visible then
    hideBox(window.modeTabs)
    return
  end
  window.modeTabs:setVisible(true)
  window.modeTabs:setMarginTop(4)
  local items = {}
  for i, m in ipairs(modes) do
    local key = m.key
    items[i] = { text = text(m.name ~= nil and m.name or key), checked = key == seasonMode, onClick = function()
      seasonMode = key
      for k, t in pairs(modeTabs) do t:setChecked(k == key) end
      page = 1
      send('get', { board = selected, group = currentGroup(), page = 1 })
    end }
  end
  for i, tab in pairs(buildTabRows(window.modeTabs, 'LeaderboardModeTab', items, 124)) do
    modeTabs[modes[i].key] = tab
  end
end

-- the dropdown shows key (no onOptionChange), its tooltip the board's description
local function syncCombo(key)
  if not window or key == nil then return end
  local combo = window.boardCombo
  local b = boardMeta(key)
  comboFilling = true
  pcall(function() combo:setCurrentOptionByData(key, true) end)
  comboFilling = false
  combo:setTooltip(b and (b.weekly and tr('Weekly: %s', tr(text(b.info))) or tr(text(b.info))) or '')
end

-- the weekly boards (Category dropdown) or the Records view (category tabs)
local function setView(records)
  window.boardCombo:setVisible(not records)
  window.categoryLabel:setVisible(not records)
  window.tabs:setVisible(records)
  window.recordsToggle:setText(records and tr('Leaderboards') or tr('Records'))
  window.searchEdit:setEnabled(true)
  if not records then
    hideBox(window.tabs)
    hideBox(window.groupTabs)
    hideBox(window.recordFilters)
    tabs, groupTabs = {}, {}
  end
end

local function selectBoard(key)
  selected = key
  syncCombo(key)
  local b = boardMeta(key)
  if b and not b.weekly and not selectedGroup then selectedGroup = meta.ownGroup end
  page = 1
  syncClassCombo()
  send('get', { board = key, group = currentGroup(), page = 1 })
end

-- the weekly boards in the dropdown, sorted by the name shown (tr: the pt-BR names sort in pt-BR)
local function buildBoardCombo()
  local combo = window.boardCombo
  boardOptions = BoardPick.options(rowsOf(meta and meta.boards), function(name) return tr(name) end)
  comboFilling = true
  combo:clearOptions()
  for _, o in ipairs(boardOptions) do combo:addOption(o.text, o.key) end
  comboFilling = false
  syncCombo(BoardPick.resolve(boardOptions, selected or savedBoard()))
end

-- a board chosen in the dropdown: kept for this character, then asked for
local function onBoardChosen(_, _, key)
  if comboFilling or recordsMode or not meta or key == nil then return end
  rememberBoard(key)
  if key ~= selected then selectBoard(key) end
end

-- ---------------------------------------------------------------- search, refresh
function search()
  if not window then return end
  local name = window.searchEdit:getText():gsub('^%s+', ''):gsub('%s+$', '')
  if name == '' then return end
  selectedName = name
  if recordsMode then
    -- the Records boards are one page: the row is picked here
    if not reselect(name) then window.ownLabel:setText(tr('%s is not on this board.', name)) end
    return
  end
  send('get', { board = selected, group = currentGroup(), page = page, find = name })
end

function clearSearch()
  if not window then return end
  window.searchEdit:setText('')
  window.searchEdit:focus()
end

function refresh()
  if not window then return end
  if recordsMode then
    if requestRecord then requestRecord() end
    return
  end
  if selected then send('get', { board = selected, group = currentGroup(), page = page }) end
end

-- ---------------------------------------------------------------- Records view
local function rBoardMeta()
  return rmeta and rboard and RecordsView.board(rmeta, rboard) or nil
end

requestRecord = function()
  if rcat == 'firsts' then
    send('rfirsts', {})
    return
  end
  if rcat == 'mine' then
    send('rmine', {})
    return
  end
  local b = rBoardMeta()
  if not b then return end
  rsel = RecordsView.normalize(b, rsel, rmeta.periods)
  send('rget', RecordsView.request(b, rsel))
end

-- the filter rows of the board shown: period, then its variants and sizes (the class is the Class dropdown)
local function buildRecordFilters()
  window.recordFilters:destroyChildren()
  local b = rBoardMeta()
  local visible = recordsMode and b ~= nil and rcat ~= 'firsts' and rcat ~= 'mine'
  syncClassCombo()
  if not visible then
    hideBox(window.recordFilters)
    return
  end
  window.recordFilters:setVisible(true)
  rsel = RecordsView.normalize(b, rsel, rmeta.periods)
  local function row(rowList, field, tip)
    local box = g_ui.createWidget('LeaderboardFilterBox', window.recordFilters)
    local items = {}
    for i, x in ipairs(rowList) do
      local key = x.key
      items[i] = { text = text(x.name ~= nil and x.name or key), tooltip = tip, checked = rsel[field] == key, onClick = function()
        rsel[field] = key
        buildRecordFilters()
        requestRecord()
      end }
    end
    buildTabRows(box, 'LeaderboardModeTab', items, 150)
    return box:getHeight()
  end
  local h = row(rmeta.periods, 'period', tr('This week resets on Monday 06:00; the season and all time stay.'))
  if #(b.variants or {}) > 0 then h = h + 3 + row(b.variants, 'variant') end
  if #(b.sizes or {}) > 0 then h = h + 3 + row(b.sizes, 'size', tr('Party size of the run.')) end
  window.recordFilters:setHeight(h)
  window.recordFilters:setMarginTop(4)
end

local function selectRecordBoard(key)
  rboard = key
  for k, t in pairs(groupTabs) do t:setChecked(k == key) end
  buildRecordFilters()
  requestRecord()
end

local function selectRecordCategory(key)
  rcat = key
  for k, t in pairs(tabs) do t:setChecked(k == key) end
  -- the boards of the category as the second tab row
  window.groupTabs:destroyChildren()
  groupTabs = {}
  local c = RecordsView.category(rmeta, key)
  local boards = c and c.boards or {}
  local visible = #boards > 1
  if visible then
    window.groupTabs:setVisible(true)
    window.groupTabs:setMarginTop(4)
    local items = {}
    for i, b in ipairs(boards) do
      local bk = b.key
      items[i] = { text = text(b.name ~= nil and b.name or bk), checked = false, onClick = function() selectRecordBoard(bk) end }
    end
    for i, tab in pairs(buildTabRows(window.groupTabs, 'LeaderboardGroupTab', items, 160)) do groupTabs[boards[i].key] = tab end
  else
    hideBox(window.groupTabs)
  end
  setInfo(c and text(c.info) or '', '', nil)
  if boards[1] then
    local keep = false
    for _, b in ipairs(boards) do keep = keep or b.key == rboard end
    selectRecordBoard(keep and rboard or boards[1].key)
  else
    rboard = nil
    buildRecordFilters()
    requestRecord()
  end
end

local function buildRecordTabs()
  setView(true)
  tabs = {}
  buildClassRows()
  local items = {}
  for i, c in ipairs(rmeta.categories) do
    local key = c.key
    items[i] = { text = c.name, checked = key == rcat, tooltip = c.info, onClick = function() selectRecordCategory(key) end }
  end
  window.tabs:setMarginTop(4)
  for i, tab in pairs(buildTabRows(window.tabs, 'LeaderboardTab', items)) do tabs[rmeta.categories[i].key] = tab end
  hideBox(window.modeTabs)
  window.seasonToggle:setVisible(false)
  selectRecordCategory(RecordsView.category(rmeta, rcat or '') and rcat or (rmeta.categories[1] and rmeta.categories[1].key))
end

local function showRecords(data)
  if not window or not recordsMode then return end
  rcurrent = data
  rAt = g_clock.seconds()
  clearRows()
  local me = ownName()
  local rows = rowsOf(data.rows)
  local c = RecordsView.category(rmeta, rcat)
  page, pages = 1, 1
  window.header.cls:setText(tr('Class'))
  window.header.guild:setText(tr('Date'))
  local podium = {}
  if data.isMine then
    window.header.value:setText(tr('Best'))
    window.header.cls:setText('')
    window.header.guild:setText('')
    for i, r in ipairs(rows) do
      addRow(i, text(r.name), '', text(r.value), '', '', nil)
    end
    setInfo(tr('My Records'), tr('Your best drop, Tower floor, rift tier and boss times. A new best shows "New record" in the game.'))
    window.ownLabel:setText('')
    window.emptyText:setText(tr('No records yet.'))
  elseif data.isFirsts then
    window.header.value:setText(tr('Date'))
    window.header.cls:setText(tr('Time'))
    window.header.guild:setText('')
    for i, r in ipairs(rows) do
      addRow(i, text(r.members ~= nil and r.members or '?'), text(r.name ~= nil and r.name or r.board),
        RecordsView.dateText(r.at), (tonumber(r.value) and r.format == 'time') and RecordsView.valueText(r.value, 'time') or '', '',
        tr('%s: realm first of %s.', text(r.board), text(data.seasonName)))
    end
    setInfo(tr('Realm firsts of %s', text(data.seasonName)),
      tr('The first player or party to defeat each boss this season holds a title for it.'))
    window.ownLabel:setText(tr('A realm first title stays for the whole season.'))
    window.emptyText:setText(tr('No boss has fallen yet this season.'))
  else
    local b = rBoardMeta() or { name = '?' }
    window.header.value:setText(tr(text(b.value)) ~= '' and tr(text(b.value)) or tr('Best'))
    for _, r in ipairs(rows) do
      local rank = tonumber(r.rank) or 0
      local party = tonumber(r.party) or 1
      addRow(rank, text(r.name), '', RecordsView.valueText(r.value, b.format),
        party > 1 and tr('party of %d', party) or text(r.vocation), RecordsView.dateText(r.at),
        party > 1 and text(r.members) or nil, me and r.name == me)
      if rank >= 1 and rank <= 3 then podium[rank] = { name = r.name, value = r.value } end
    end
    local period
    for _, p in ipairs(rmeta.periods) do if p.key == data.period then period = p.name end end
    if data.period == 'season' then period = text(data.seasonName ~= nil and data.seasonName or period) end
    setInfo(tr('%s  -  %s', text(b.name), text(period)), RecordsView.recordText(b, data))
    window.ownLabel:setText(RecordsView.ownText(b, data))
    window.emptyText:setText(tr('No result on this board in this view yet.'))
    showPodium(podium, b, function(r) return RecordsView.valueText(r.value, b.format) end)
  end
  if data.isMine or data.isFirsts then showPodium({}, nil, nil) end
  syncPager()
  window.emptyText:setVisible(#rows == 0)
  window.ownLabel:setTooltip(tr('Weekly top 3 of every board: the %s title and the %s name plate badge for a week. Ties go to the earlier time.',
    text(c and c.title or tr('category')), text(rmeta.badge)))
  reselect(selectedName)
  updateTimer()
end

function toggleRecords()
  if not window then return end
  closeClassPopup()
  recordsMode = not recordsMode
  if recordsMode then
    setView(true)
    if rmeta and rmeta.complete then
      buildRecordTabs()
    else
      rparts = nil
      send('rmeta', {})
    end
  else
    setView(false)
    if meta then
      onMetaRebuild()
      if selected then selectBoard(selected) end
    end
  end
end

-- ---------------------------------------------------------------- protocol
local function onMeta(data)
  meta = data
  if recordsMode and data.open then
    -- the window was opened again from the menu: back to the weekly boards
    recordsMode = false
  end
  if data.open then seasonView = false seasonMode = 'all' end
  local season = type(data.season) == 'table' and data.season or nil
  if not season then seasonView = false seasonMode = 'all' end
  window.seasonToggle:setVisible(season ~= nil)
  window.seasonToggle:setText(season and tr('%s only', text(season.tag ~= nil and season.tag or tr('Season'))) or '')
  window.seasonToggle:setTooltip(season and tr('Show only the characters of %s.', text(season.name)) or '')
  window.seasonToggle:setChecked(seasonView)
  if not selectedGroup then selectedGroup = data.ownGroup end
  if not recordsMode then
    setView(false)
    buildBoardCombo()
    buildClassRows()
  end
  buildModeTabs()
  if data.open then show() end
end

-- the weekly boards again (leaving the Records view)
function onMetaRebuild()
  local season = meta and type(meta.season) == 'table' and meta.season or nil
  window.seasonToggle:setVisible(season ~= nil)
  setView(false)
  buildBoardCombo()
  buildClassRows()
  buildModeTabs()
end

-- a board or group key as the server sent it: a string or a finite number, else nothing (it is sent back in "get")
local function boardKey(v)
  if type(v) == 'string' or (type(v) == 'number' and v == v and v ~= math.huge and v ~= -math.huge) then return v end
  return nil
end

local function onBoardData(data)
  data.key, data.group = boardKey(data.key), boardKey(data.group)
  current = data
  if recordsMode then return end
  boardAt = g_clock.seconds()
  refreshAsked = false
  if selected ~= data.key then selected = data.key end
  local db = boardMeta(data.key)
  if db and db.weekly and db.byClass then
    classGroup = data.group
  elseif db and not db.weekly and data.group then
    selectedGroup = data.group
  end
  syncCombo(data.key)
  syncClassCombo()
  showBoard()
end

-- the base client joins the parts of a long answer and decodes it (registerExtendedJSONOpcode)
local function onExtendedOpcode(protocol, opcode, msg)
  if type(msg) ~= 'table' then return end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'meta' then
    onMeta(data)
  elseif msg.action == 'board' then
    onBoardData(data)
  elseif msg.action == 'rcat' then
    rparts = RecordsView.addPart(rparts, data)
  elseif msg.action == 'rmeta' then
    rmeta = RecordsView.finish(rparts, data)
    rparts = nil
    if recordsMode then buildRecordTabs() end
  elseif msg.action == 'rboard' then
    if data.board == rboard then showRecords(data) end
  elseif msg.action == 'rfirsts' then
    if rcat == 'firsts' then
      data.isFirsts = true
      showRecords(data)
    end
  elseif msg.action == 'rmine' then
    if rcat == 'mine' then
      data.isMine = true
      showRecords(data)
    end
  end
end

-- ---------------------------------------------------------------- window
function toggleSeason()
  seasonView = not seasonView
  if not seasonView then seasonMode = 'all' end
  if window then
    window.seasonToggle:setChecked(seasonView)
    buildModeTabs()
  end
  page = 1
  send('get', { board = selected, group = currentGroup(), page = 1 })
end

function show()
  if not window then return end
  window:show()
  window:raise()
  window:focus()
  if not tickEvent then tick() end
end

function hide()
  closeClassPopup()
  if window then window:hide() end
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
end

function toggle()
  if not window then return end
  if window:isVisible() then
    hide()
    return
  end
  -- the server answers with meta (open) and the board, which shows the window; the first open of a character asks for
  -- the board it chose last (an unknown key gets the World Boss board)
  send('open', { board = selected or savedBoard() })
end

local function onGameEnd()
  hide()
  recordsMode, rparts, rmeta, rcat, rboard, rsel, rcurrent = false, nil, nil, nil, nil, {}, nil
  meta, current, selected, selectedGroup, classGroup = nil, nil, nil, nil, nil
  tabs, groupTabs, modeTabs, seasonMode = {}, {}, {}, 'all'
  boardOptions, classRows, rowWidgets, selectedName = {}, {}, {}, nil
  page, pages = 1, 1
  if window then
    window.boardCombo:clearOptions()
    window.searchEdit:setText('')
    setView(false)
  end
end

function init()
  window = g_ui.displayUI('leaderboard')
  window:hide()
  window.boardCombo.onOptionChange = onBoardChosen
  window.pageCombo.onOptionChange = onPageChosen
  -- the pager glyphs and the rank column (no words: nothing to translate)
  window.firstButton:setText('<<')
  window.prevButton:setText('<')
  window.nextButton:setText('>')
  window.lastButton:setText('>>')
  window.header.rank:setText('#')
  window.searchEdit.onTextChange = function(_, t) window.searchClear:setVisible(t ~= nil and t ~= '') end
  window.searchEdit.onKeyPress = function(_, keyCode)
    if keyCode == KeyEnter or keyCode == KeyReturn then search() return true end
    return false
  end
  syncPager()
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  closeClassPopup()
  if window then
    window:destroy()
    window = nil
  end
  meta, current, tabs, groupTabs, boardOptions, classRows, rowWidgets = nil, nil, {}, {}, {}, {}, {}
end
