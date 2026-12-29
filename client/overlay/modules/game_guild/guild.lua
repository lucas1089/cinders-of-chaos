-- Guild window: guild level and XP bar, perks, members' contribution, guild bank, guild hall (status, rent, upgrades
-- with buttons for the leader and vice-leaders), Guild Stash with its log, and the weekly "Top guild" board.
-- Server: server/data/scripts/chaos/guild.lua + guild_hall.lua, extended opcode 252 (JSON {action, data}).
--   server -> client  state {open, tab, guild, perks = {now, list}, members, hall, depot, log, top}
--                     none {open, text}          (not in a guild)
--                     message {ok, text}         (result of an action, shown under the list)
--                     openModule {name}          (the hall's crafting bench opens game_crafting)
--                     stash {...} | stashClose {text} (the Guild Stash window, O1006: guildstash.lua)
--   client -> server  open {tab} | refresh {tab} | deposit {amount} | withdraw {amount} | buyHall {from} |
--                     upgrade {key} | payRent | scroll, and the Guild Stash actions of guildstash.lua
-- Registered as a JSON opcode: the Guild Stash payload can pass 8192 bytes and comes in parts (Chaos.sendChunked).
-- The top menu (Social -> Guild) calls toggle().
-- UI revamp batch 9 (audit H13): one kit window for the guild and its wars, a rail on the left in place of the tabs. This
-- file is the host: guildPage(key) gives game_guildwar the panel of the war page, registerPage(key, {onShow, onHide,
-- select}) its hooks, openGuildPage(key, railKey) opens the window on it, isGuildOpen(key) tells, markRail(railKey)
-- marks the rail, closeGuild() closes the window.

local OPCODE = 252

local WAR_KEYS = { wars = true, declare = true, board = true, boss = true }
local RAIL = { overview = 'railOverview', members = 'railMembers', hall = 'railHall', depot = 'railDepot', top = 'railTop',
  wars = 'railWars', declare = 'railDeclare', board = 'railBoard', boss = 'railBoss' }

local window
local state
local currentTab = 'overview'
local page = 'guild' -- the page on show: guild | war
local pages = {} -- key -> panel
local hooks = {} -- key -> {onShow, onHide, select} of a page another module fills
local guildPanel -- the guild page

-- a token of the kit (client_chaos_theme), the hex its value has when the theme is not loaded
local function kit(name, hex)
  local K = rawget(_G, 'ChaosKit')
  return (K and K.color and K.color(name, hex)) or hex
end
local MUTED = '#9b8c77' -- text.muted

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    data = data or {}
    data.tab = data.tab or currentTab
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data }))
  end
end

local function list(value)
  local out = {}
  if type(value) == 'table' then
    for _, v in ipairs(value) do out[#out + 1] = v end
  end
  return out
end

-- ---------------------------------------------------------------- rows
local function rows() return guildPanel.rowList end

local function section(text)
  local w = g_ui.createWidget('GuildSection', rows())
  w:setText(text)
  return w
end

local function text(t, color)
  local w = g_ui.createWidget('GuildText', rows())
  w:setText(t)
  if color then w:setColor(color) end
  return w
end

local function buttonRow(label, buttonText, enabled, onClick, right, tooltip, color)
  local w = g_ui.createWidget('GuildButtonRow', rows())
  w.label:setText(label)
  if color then w.label:setColor(color) end
  w.right:setText(right or '')
  if buttonText then
    w.button:setText(buttonText)
    w.button:setEnabled(enabled and true or false)
    if tooltip and tooltip ~= '' then w.button:setTooltip(tooltip) end
    w.button.onClick = onClick
  else
    w.button:setVisible(false)
    w.button:setWidth(0)
  end
  return w
end

-- ---------------------------------------------------------------- tabs
local function fillOverview(d)
  local g = d.guild or {}
  section(tr('Perks for online members'))
  text(GuildMath.perksNow(d.perks and d.perks.now), kit('success', '#5fb35a'))
  for _, p in ipairs(list(d.perks and d.perks.list)) do
    text(string.format('%s %d: %s', tr('Level'), tonumber(p.level) or 0, tostring(p.text or '')), p.active and kit('text.primary', '#f0e4d0') or kit('text.disabled', '#5e5348'))
  end
  if g.scroll then
    buttonRow(tr('Guild hall scroll (one a day)'), tr('Take'), not g.scrollTaken, function() send('scroll') end,
      g.scrollTaken and tr('taken today') or '')
  end
  section(tr('Guild bank: %s gold', GuildMath.money(g.bank)))
  local bank = g_ui.createWidget('GuildBankRow', rows())
  bank.amount:setText('')
  bank.deposit.onClick = function()
    local n = GuildMath.parseAmount(bank.amount:getText())
    if n then send('deposit', { amount = n }) end
  end
  bank.withdraw:setEnabled(g.canWithdraw == true)
  bank.withdraw:setTooltip(g.canWithdraw and '' or tr('Only the guild leader can withdraw.'))
  bank.withdraw.onClick = function()
    local n = GuildMath.parseAmount(bank.amount:getText())
    if n then send('withdraw', { amount = n }) end
  end
  text(tr('Deposits come from your carried gold, then your bank balance (at least %s). Withdrawals go to the leader\'s bank balance.',
    GuildMath.money(g.minDeposit)), kit('text.muted', MUTED))
  section(tr('Guild log'))
  local log = list(d.log)
  if #log == 0 then text(tr('Nothing yet.'), kit('text.muted', MUTED)) end
  for _, line in ipairs(log) do text(tostring(line)) end
end

local function fillMembers(d)
  section(tr('Contribution (guild XP)'))
  local members = list(d.members)
  if #members == 0 then text(tr('No members.'), kit('text.muted', MUTED)) end
  for _, m in ipairs(members) do
    buttonRow(GuildMath.memberText(m), nil, false, nil, GuildMath.memberPoints(m), nil, m.online and kit('success', '#5fb35a') or nil)
  end
  text(tr('Guild XP comes from experience (a 1 percent share, capped per day), bounties, rifts, world bosses, invasions and the guild siege.'), kit('text.muted', MUTED))
end

local function fillHall(d)
  local h = d.hall or {}
  if not h.owned then
    section(tr('Guild hall'))
    text(tr('A guild hall costs %s gold and needs guild level %d. The guild leader buys it.', GuildMath.money(h.cost), tonumber(h.level) or 0))
    buttonRow(tr('Pay from the guild bank'), tr('Buy'), h.canBuyBank, function() send('buyHall', { from = 'bank' }) end, nil, h.reason)
    buttonRow(tr('Pay with your own gold'), tr('Buy'), h.canBuySelf, function() send('buyHall', { from = 'self' }) end, nil, h.reasonSelf)
    if h.reason and h.reason ~= '' then text(h.reason, kit('text.muted', MUTED)) end
    return
  end
  section(tr('Guild hall (slot %d)', tonumber(h.slot) or 0))
  text(GuildMath.rentText(h), GuildMath.rentColor(h))
  buttonRow(tr('Weekly rent from the guild bank'), tr('Pay rent'), h.canManage, function() send('payRent') end,
    GuildMath.money(h.rent) .. ' gold', h.canManage and '' or tr('Leader and vice-leaders only.'))
  text(tr('Enter through the portal in the main city. Unpaid rent locks the upgrades; nothing is deleted.'), kit('text.muted', MUTED))
  section(tr('Upgrades'))
  for _, u in ipairs(list(h.upgrades)) do
    local maxed = (tonumber(u.tier) or 0) >= (tonumber(u.max) or 1)
    local row = buttonRow(GuildMath.upgradeText(u), not maxed and tr('Buy'), h.canManage and u.canBuy,
      function() send('upgrade', { key = u.key }) end, nil, u.reason, maxed and (u.active and kit('success', '#5fb35a') or kit('danger.text', '#f07a66')) or nil)
    row:setTooltip(tostring(u.info or ''))
  end
  if #list(h.hub) > 0 then
    section(tr('Teleport hub'))
    text(table.concat(list(h.hub), ', '))
  end
end

local function fillDepot(d)
  local dep = d.depot or {}
  if not dep.owned then
    section(tr('Guild Stash'))
    text(tr('Your guild hall has no Guild Stash yet (a hall upgrade).'), kit('text.muted', MUTED))
    return
  end
  section(tr('Guild Stash (%d / %d)%s', tonumber(dep.used) or 0, tonumber(dep.capacity) or 0, dep.active and '' or tr(' - LOCKED')))
  text(tr('Open the Guild Stash at the large trunk in your guild hall: tabs, search, pinned items and permissions.'), kit('text.muted', MUTED))
  if (tonumber(dep.tabs) or 0) > 0 then text(tr('Tabs: %d', tonumber(dep.tabs) or 0)) end
  section(tr('Stash log'))
  local log = list(dep.log)
  if #log == 0 then text(tr('Nothing yet.'), kit('text.muted', MUTED)) end
  for _, line in ipairs(log) do text(tostring(line)) end
end

local function fillTop(d)
  local top = d.top or {}
  section(tr('Top guilds this week (resets in %s)', GuildMath.duration(top.resetIn)))
  local r = list(top.rows)
  if #r == 0 then text(tr('No guild earned guild XP this week yet.'), kit('text.muted', MUTED)) end
  for _, t in ipairs(r) do
    buttonRow(GuildMath.topText(t), nil, false, nil, GuildMath.money(t.points) .. ' GXP', nil, t.own and kit('accent', '#ec8233') or nil)
  end
  if top.lastWinner and top.lastWinner ~= '' then
    text(tr('Top guild of last week: %s', top.lastWinner), kit('warning', '#e3c04f'))
  end
end

local FILL = { overview = fillOverview, members = fillMembers, hall = fillHall, depot = fillDepot, top = fillTop }

local function render()
  if not window then return end
  rows():destroyChildren()
  if page == 'guild' then markRail(currentTab) end
  local ES = rawget(_G, 'ChaosEmptyState')
  if ES and guildPanel then ES.hide(guildPanel) end
  if not state then return end
  local g = state.guild or {}
  local gp = guildPanel
  gp.guildName:setText(tostring(g.name or ''))
  gp.levelLabel:setText(GuildMath.levelText(g))
  gp.xpBar:setPercent(GuildMath.percent(g))
  gp.xpBar:setText(GuildMath.xpText(g))
  gp.subLine:setText(tr('You: %s. This week: %s GXP%s.', tostring(g.rankName or ''), GuildMath.money(g.weekPoints),
    (tonumber(g.weekRank) or 0) > 0 and tr(', rank %d of the guilds', g.weekRank) or ''))
  local fill = FILL[currentTab] or fillOverview
  local ok, err = pcall(fill, state)
  if not ok then g_logger.error('[guild] ' .. tostring(err)) end
end

local function selectTab(key)
  currentTab = key
  render()
  send('refresh')
end

-- ---------------------------------------------------------------- window (the host)
local function runHook(key, name, ...)
  local h = hooks[key]
  if h and type(h[name]) == 'function' then
    local ok, err = pcall(h[name], ...)
    if not ok then g_logger.warning('[guild] page ' .. tostring(key) .. ' ' .. name .. ': ' .. tostring(err)) end
  end
end

-- the rail entry of `railKey` is marked, the others not
function markRail(railKey)
  if not window then return end
  for key, id in pairs(RAIL) do
    local row = window:recursiveGetChildById(id)
    if row then row:setChecked(key == railKey) end
  end
end

-- `quiet`: the page's onShow hook is not run (its module opened it itself, from a server message)
local function showPage(key, quiet)
  if not pages[key] then key = 'guild' end
  local old = page
  page = key
  for k, p in pairs(pages) do p:setVisible(k == key) end
  if window and window:isVisible() and old ~= key then
    runHook(old, 'onHide')
    if not quiet then runHook(key, 'onShow') end
  end
end

local function showWindow()
  if not window then return false end
  local was = window:isVisible()
  window:show()
  window:raise()
  window:focus()
  return was
end

function show()
  local was = showWindow()
  if page ~= 'guild' then
    showPage('guild')
  elseif not was then
    runHook('guild', 'onShow')
  end
  markRail(currentTab)
end

function hide()
  if window and window:isVisible() then
    window:hide()
    runHook(page, 'onHide')
  end
end

function closeGuild() hide() end

function toggle()
  if not window then return end
  if window:isVisible() and page == 'guild' then
    hide()
    return
  end
  send('open') -- the server answers with state, which shows the window
end

-- a rail entry: a guild part opens here, a war part on the war page (its module asks its server)
function rail(key)
  if WAR_KEYS[key] then
    if not hooks.war then return end
    local was = showWindow()
    local switched = page ~= 'war'
    if switched then showPage('war', true) end
    markRail(key)
    runHook('war', 'select', key, not was or switched)
    return
  end
  if page ~= 'guild' then showPage('guild') end
  markRail(key)
  selectTab(key)
end

-- the host API for game_guildwar ('war')
function guildPage(key) return pages[key] end

function registerPage(key, h) hooks[key] = h end

function openGuildPage(key, railKey, quiet)
  showWindow()
  if page ~= key then showPage(key, quiet) end
  markRail(railKey or (key == 'guild' and currentTab) or nil)
end

function isGuildOpen(key)
  return window ~= nil and window:isVisible() and (key == nil or page == key)
end

local function onExtendedOpcode(protocol, opcode, buffer)
  -- the JSON opcode hands a decoded table; a string (a test, an older path) is decoded here
  local msg = buffer
  if type(buffer) == 'string' then
    local ok, decoded = pcall(json.decode, buffer)
    msg = ok and decoded or nil
  end
  if type(msg) ~= 'table' then
    g_logger.error('[guild] invalid JSON: ' .. tostring(buffer))
    return
  end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'stash' or msg.action == 'stashClose' then
    onStashMessage(msg.action, data)
    return
  end
  if msg.action == 'state' then
    -- the parts the window indexes are tables, or left out (game_chaosguard/opcode_fuzz_test.lua)
    for _, k in ipairs({ 'guild', 'perks' }) do
      if type(data[k]) ~= 'table' then data[k] = nil end
    end
    state = data
    if data.open and data.tab and FILL[data.tab] then currentTab = data.tab end
    render()
    if data.open then show() end
  elseif msg.action == 'none' then
    state = nil
    render()
    guildPanel.guildName:setText(tr('No guild'))
    guildPanel.levelLabel:setText('')
    guildPanel.xpBar:setPercent(0)
    guildPanel.xpBar:setText('')
    guildPanel.subLine:setText('')
    guildPanel.statusLabel:setText(tostring(data.text or ''))
    -- not in a guild: the kit empty state over the empty list, the server's line under it (UI audit 22)
    local ES = rawget(_G, 'ChaosEmptyState')
    if ES then
      ES.show(guildPanel, { over = 'listFrame', icon = '/images/chaos/kit/empty_guild.png', title = tr('You are not in a guild.'),
        hint = tr('Guilds are founded and joined on the website.') })
      guildPanel.statusLabel:setText('')
    end
    if data.open then show() end
  elseif msg.action == 'message' then
    onStashMessage('message', data)
    guildPanel.statusLabel:setText(tostring(data.text or ''))
    guildPanel.statusLabel:setColor(data.ok and kit('success', '#5fb35a') or kit('danger.text', '#f07a66'))
  elseif msg.action == 'openModule' then
    local mod = type(data.name) == 'string' and modules[data.name]
    if mod and mod.toggle then
      pcall(mod.toggle)
    end
  end
end

local function onGameEnd()
  hide()
  closeStash()
  state = nil
end

function init()
  window = g_ui.displayUI('guild')
  pcall(function() modules.game_howitworks.attach(window, 'guild') end) -- game_howitworks: the ? button
  window:hide()
  guildPanel = window:recursiveGetChildById('guildPage')
  pages.guild = guildPanel
  pages.war = window:recursiveGetChildById('warPage')
  showPage('guild')
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedJSONOpcode(OPCODE)
  terminateStash()
  if window then window:destroy() window = nil end
  pages, hooks, guildPanel, page = {}, {}, nil, 'guild'
  state = nil
end
