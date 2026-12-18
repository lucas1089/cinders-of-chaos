-- Season Pass page of the Season window (game_season hosts it, UI revamp batch 11): the account's season pass (tier, pass XP, free and premium track with Claim buttons), the
-- daily and weekly challenges with the day's pass XP per source, and the Packs page (the premium pass and the season
-- packs: buy, upgrade for the difference, gift to another character). Pure helpers: passview.lua.
-- Server: server/data/scripts/chaos/seasonpass.lua, extended opcode 227 (JSON {action, data}).
--   server -> client  state {open, season = {id, name, tag, status, pass, endsIn, startsIn, claimEndsIn}, tier, maxTier,
--                            xp, into, need, premium, claimed = {free "0101..", premium "..."}, coins,
--                            daily / weekly = {resetIn, list = [{key, text, progress, target, done, xp}]},
--                            realmwar = the same, the Realm War weekly set, only while the war is on (O864),
--                            sources = [{key, name, today, cap}],
--                            offers = [{what, name, price, why, owned, full, look, contents, text}], frame = {name, on},
--                            coinBack = {back, total, week, cap, waiting} (premium only; cap nil after the season)}
--                     tiers {season, first, last, total, rows = [{tier, cost, free, premium}]}
--                            a reward: {kind, text, item, count, look, addons, color}
--                     giftPrice {what, name, price}     notice {text}
--   client -> server  open | tiers {season} | claim {tier, track} | claimAll | buy {what, price, gift?}
--                     giftPrice {what, gift} | frame {on}
-- The top menu (Adventure > Season Pass) calls toggle(). Tier-up toasts come through game_chaosnotify ("seasonpass").

local OPCODE = 227

local window
local state            -- last state received
local stateAt = 0      -- g_clock.seconds() when it arrived
local tiers            -- PassView.mergeTiers cache
local tiersAsked       -- season id the tiers were asked for
local page = 'rewards'
local tabs = {}
local tickEvent
local box              -- open confirm / input box
local builtSeason      -- season id the tier rows were built for
local rows = {}        -- tier -> row widget
local milestoneRows = {} -- O871 phase 4: the season track's milestone rows under the tiers
local pendingGift      -- {what, offer} while the server prices a gift
local hooks            -- the page hooks given to the host

-- the Season window of game_season hosts the page
local function host() return modules.game_season end
local function isOpen()
  local h = host()
  return window ~= nil and h ~= nil and h.isSeasonOpen ~= nil and h.isSeasonOpen('pass') or false
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function closeBox()
  if box then box:destroy() box = nil end
end

local function list(v)
  return type(v) == 'table' and v or {}
end

-- ---------------------------------------------------------------- header
local function updateTimer()
  if not window or not state then return end
  local s = type(state.season) == 'table' and state.season or nil
  local passed = g_clock.seconds() - stateAt
  if not s then
    window.timerLabel:setText('')
  elseif s.status == 'active' then
    window.timerLabel:setText(tr('Season ends in %s', PassView.formatTime(PassView.left(s.endsIn, 0, passed))))
  elseif s.status == 'grace' then
    window.timerLabel:setText(tr('Season over: claim within %s', PassView.formatTime(PassView.left(s.claimEndsIn, 0, passed))))
  elseif s.status == 'upcoming' then
    window.timerLabel:setText(tr('Starts in %s', PassView.formatTime(PassView.left(s.startsIn, 0, passed))))
  elseif s.status == 'soon' then
    window.timerLabel:setText(tr('Starts: Coming soon'))
  else
    window.timerLabel:setText('')
  end
  if state.daily then
    window.challengesPage.dailyTitle:setText(tr('Daily challenges (new in %s)',
      PassView.formatTime(PassView.left(state.daily.resetIn, 0, passed))))
  end
  if state.weekly then
    window.challengesPage.weeklyTitle:setText(tr('Weekly challenges (new in %s)',
      PassView.formatTime(PassView.left(state.weekly.resetIn, 0, passed))))
  end
end

local function tick()
  tickEvent = nil
  if not window or not isOpen() then return end
  updateTimer()
  tickEvent = scheduleEvent(tick, 1000)
end

local function showHeader()
  local s = type(state.season) == 'table' and state.season or nil
  local tp = window.tierPanel
  if not s then
    window.nameLabel:setText(tr('Season Pass'))
    tp.tierLabel:setText(tr('No season'))
    tp.trackLabel:setText('')
    tp.xpBar:setPercent(0)
    tp.xpBar:setText(tr('No season pass is running.'))
    tp.claimAllButton:setEnabled(false)
    return
  end
  window.nameLabel:setText(string.format('%s - %s %s', s.pass or '?', s.name or '?', s.tag or ''))
  tp.tierLabel:setText(tr('Tier %d / %d', tonumber(state.tier) or 0, tonumber(state.maxTier) or 0))
  tp.trackLabel:setText(state.premium and tr('Premium track') or tr('Free track'))
  tp.trackLabel:setColor(state.premium and '#ec8233' or '#9b8c77')
  local pct, text = PassView.progress(state)
  tp.xpBar:setPercent(pct)
  tp.xpBar:setText(text)
  local n = PassView.claimableCount(state)
  tp.claimAllButton:setText(n > 0 and tr('Claim all (%d)', n) or tr('Claim all'))
  tp.claimAllButton:setEnabled(n > 0)
  updateTimer()
end

-- ---------------------------------------------------------------- rewards page
local CELL_TEXT = { claimed = '#5fb35a', claimable = '#e3c04f', premium = '#9b8c77', locked = '#9b8c77', closed = '#5e5348' }

-- the badge of a reward with no item or look: the glyph of its kind, the letter only without the atlas
local function setBadge(badge, kind, letter, colour)
  local img = PassView.glyphImage(kind)
  if img then
    badge:setText('')
    badge:setImageSource(img.source)
    badge:setImageClip(img.clip)
    badge:setImageColor(colour or '#b48cff')
  else
    badge:setText(letter or '')
    if colour then badge:setColor(colour) end
  end
  badge:setVisible(true)
end

local function fillCell(cell, reward, tier, track)
  cell.item:setVisible(false)
  cell.look:setVisible(false)
  cell.badge:setVisible(false)
  if type(reward) ~= 'table' then
    cell.text:setText('')
    cell.claim:setVisible(false)
    return
  end
  if reward.item and tonumber(reward.item) and tonumber(reward.item) > 0 then
    cell.item:setItemId(tonumber(reward.item))
    cell.item:setItemCount(tonumber(reward.count) or 1)
    cell.item:setVisible(true)
  elseif reward.look then
    cell.look:setOutfit({ type = tonumber(reward.look) or 0, head = 78, body = 94, legs = 114, feet = 0,
      addons = tonumber(reward.addons) or 0 })
    cell.look:setVisible(true)
  else
    local glyph = { title = 'T', portal = 'P', frame = 'F', shader = 'S', cosmetic = 'C' }
    setBadge(cell.badge, reward.kind, glyph[reward.kind], reward.color)
  end
  cell.text:setText(reward.text or '')
  cell.claim.onClick = function() send('claim', { tier = tier, track = track }) end
end

local function paintRow(row, tier)
  for _, track in ipairs({ PassView.FREE, PassView.PREMIUM }) do
    local cell = track == PassView.FREE and row.free or row.premium
    local st = PassView.cellState(state, tier, track)
    cell.text:setColor(CELL_TEXT[st] or '#f0e4d0')
    cell.claim:setVisible(st == 'claimable' or st == 'claimed')
    cell.claim:setEnabled(st == 'claimable')
    cell.claim:setText(st == 'claimed' and tr('Got it') or tr('Claim'))
    local tip = ({ premium = tr('Premium track: unlock it on the Packs page.'), locked = tr('Reach tier %d first.', tier),
      closed = tr('The claim window of this season is over.') })[st]
    cell:setTooltip(tip or '')
    cell.text:setOpacity(st == 'locked' and 0.6 or 1)
  end
  local reached = tier <= (tonumber(state.tier) or 0)
  row.tier:setColor(reached and '#e3c04f' or '#9b8c77')
end

-- the tier rows (two cells per tier) are built when the window is shown: the login's state and tiers messages only
-- keep the data (building them while hidden took seconds on a slow phone, in the event that had to answer the server)
local rowsStale = false
local function buildRows()
  if not (window and isOpen()) then
    rowsStale = true
    return
  end
  rowsStale = false
  local tp = window.rewardsPage
  if not tiers or not state or not state.season or tiers.season ~= state.season.id then return end
  if builtSeason ~= tiers.season then
    tp.tierList:destroyChildren()
    rows = {}
    milestoneRows = {}
    for t = 1, tiers.total do
      local r = tiers.rows[t]
      local row = g_ui.createWidget('PassTierRow', tp.tierList)
      row.tier:setText(tostring(t))
      fillCell(row.free, r and r.free, t, PassView.FREE)
      fillCell(row.premium, r and r.premium, t, PassView.PREMIUM)
      rows[t] = row
    end
    builtSeason = tiers.season
    tp.loadingText:setVisible(false)
  end
  for t, row in pairs(rows) do
    paintRow(row, t)
  end
  -- O871 phase 4: the season's reward track as milestones of the free track, rebuilt with each state (a few rows)
  for _, w in ipairs(milestoneRows) do w:destroy() end
  milestoneRows = {}
  for _, m in ipairs(PassView.milestoneRows(state)) do
    local row = g_ui.createWidget('PassTierRow', tp.tierList)
    row.tier:setText('*')
    row.tier:setColor(m.color)
    fillCell(row.free, { kind = 'milestone', text = m.text .. '  (' .. m.progress .. ')' }, 0, PassView.FREE)
    setBadge(row.free.badge, m.kind, m.glyph, m.color)
    row.free.text:setColor(m.color)
    row.free.claim:setVisible(false)
    fillCell(row.premium, nil, 0, PassView.PREMIUM)
    row:setTooltip(m.tip)
    milestoneRows[#milestoneRows + 1] = row
  end
end

local function scrollToCurrent()
  local row = rows[math.max(1, math.min(#rows, (tonumber(state and state.tier) or 0) + 1))]
  if row then window.rewardsPage.tierList:ensureChildVisible(row) end
end

-- ---------------------------------------------------------------- challenges page
local function fillChallenges(listWidget, data)
  listWidget:destroyChildren()
  for _, c in ipairs(list(data and data.list)) do
    local row = g_ui.createWidget('PassChallengeRow', listWidget)
    local text, ptext, pct = PassView.challenge(c)
    row.text:setText(text)
    row.progress:setPercent(pct)
    row.progress:setText(ptext)
    row.reward:setText(tr('+%d XP', tonumber(c.xp) or 0))
    if c.done then row.text:setColor('#5fb35a') end
  end
end

local function showChallenges()
  local cp = window.challengesPage
  local running = state.daily ~= nil
  cp.closedText:setVisible(not running)
  for _, w in ipairs({ cp.dailyTitle, cp.dailyList, cp.weeklyTitle, cp.weeklyList, cp.sourcesTitle, cp.sourcesLabel }) do
    w:setVisible(running)
  end
  if not running then return end
  fillChallenges(cp.dailyList, state.daily)
  fillChallenges(cp.weeklyList, PassView.weeklyRows(state))
  local parts = {}
  for _, s in ipairs(list(state.sources)) do parts[#parts + 1] = PassView.sourceLine(s) end
  cp.sourcesLabel:setText(table.concat(parts, '    '))
end

-- ---------------------------------------------------------------- packs page
local function confirmBuy(offer, price, gift)
  closeBox()
  local what = offer.what
  local text
  if gift then
    text = tr('Give %s to %s for %d Chaos Coins?', offer.name, gift, price)
  elseif price < (tonumber(offer.full) or price) then
    text = tr('Upgrade to %s for %d Chaos Coins (the difference to what your account owns)?', offer.name, price)
  else
    text = tr('Buy %s for %d Chaos Coins?', offer.name, price)
  end
  local function yes()
    closeBox()
    send('buy', { what = what, price = price, gift = gift })
  end
  box = displayGeneralBox(tr('Season Pass'), text, { { text = tr('Yes'), callback = yes }, { text = tr('No'), callback = closeBox },
    anchor = AnchorHorizontalCenter }, yes, closeBox)
end

local function askGift(offer)
  closeBox()
  if not UIInputBox then return end
  box = UIInputBox.create(tr('Gift %s', offer.name), function(name)
    box = nil
    name = tostring(name or ''):gsub('^%s+', ''):gsub('%s+$', '')
    if name ~= '' then
      pendingGift = { what = offer.what, offer = offer }
      send('giftPrice', { what = offer.what, gift = name })
    end
  end, function() box = nil end)
  box:addLineEdit(tr('Character name:'), '', 32)
  box:display()
end

local function showPacks()
  local pp = window.packsPage
  pp.coinsLabel:setText(tr('Your Chaos Coins: %d', tonumber(state.coins) or 0))
  -- the coins back of the premium track: paid this season, this week (weekly cap) and waiting (owner 2026-12-08)
  local refund = PassView.coinLine(state.coinBack)
  pp.refundLabel:setText(refund)
  pp.refundLabel:setVisible(refund ~= '')
  local f = state.frame
  pp.frameBox:setVisible(type(f) == 'table')
  if type(f) == 'table' then
    pp.frameBox:setText(tr('Show %s', f.name or ''))
    pp.frameBox.onCheckChange = nil
    pp.frameBox:setChecked(f.on and true or false)
    pp.frameBox.onCheckChange = function(_, on) send('frame', { on = on }) end
  end
  pp.offerList:destroyChildren()
  for _, offer in ipairs(list(state.offers)) do
    local row = g_ui.createWidget('PassOfferRow', pp.offerList)
    row.name:setText(offer.name or '?')
    if offer.look then
      row.look:setOutfit({ type = tonumber(offer.look) or 0, head = 78, body = 94, legs = 114, feet = 0, addons = 3 })
      row.look:setVisible(true)
    elseif tonumber(offer.item) then
      row.item:setItemId(tonumber(offer.item))
      row.item:setVisible(true)
    end
    local contents = offer.text or table.concat(list(offer.contents), ', ')
    if not offer.owned and offer.why and offer.why ~= 'Owned.' then
      contents = contents .. '\n' .. offer.why
    end
    row.contents:setText(contents)
    local text, enabled = PassView.offerButton(offer)
    row.buy:setText(text)
    row.buy:setEnabled(enabled)
    row.buy.onClick = function() confirmBuy(offer, tonumber(offer.price) or 0) end
    local season = type(state.season) == 'table' and state.season or {}
    row.gift:setEnabled(season.status == 'active')
    row.gift.onClick = function() askGift(offer) end
  end
end

-- ---------------------------------------------------------------- pages
local function showPage(name)
  page = name
  if not window then return end
  for key, tab in pairs(tabs) do tab:setChecked(key == name) end
  window.rewardsPage:setVisible(name == 'rewards')
  window.challengesPage:setVisible(name == 'challenges')
  window.packsPage:setVisible(name == 'packs')
end

local function showState()
  if not window or not state then return end
  showHeader()
  if state.season then
    if not tiers or tiers.season ~= state.season.id then
      if tiersAsked ~= state.season.id then
        tiersAsked = state.season.id
        send('tiers', { season = state.season.id })
      end
    else
      buildRows()
    end
    showChallenges()
    showPacks()
  end
end

-- ---------------------------------------------------------------- protocol
local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then
    g_logger.error('[season pass] invalid JSON: ' .. tostring(msg))
    return
  end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    local first = state == nil
    -- the parts the window indexes must be tables (game_chaosguard/opcode_fuzz_test.lua)
    for _, k in ipairs({ 'season', 'daily', 'weekly', 'realmwar' }) do
      if type(data[k]) ~= 'table' then data[k] = nil end
    end
    state = data
    stateAt = g_clock.seconds()
    showState()
    if data.open then
      show()
      if first or page == 'rewards' then scheduleEvent(scrollToCurrent, 50) end
    end
  elseif msg.action == 'tiers' then
    local complete
    tiers, complete = PassView.mergeTiers(tiers, data)
    if complete then
      builtSeason = nil
      buildRows()
      scheduleEvent(scrollToCurrent, 50)
    end
  elseif msg.action == 'giftPrice' then
    local p = pendingGift
    pendingGift = nil
    if p and p.what == data.what then
      confirmBuy(p.offer, tonumber(data.price) or 0, data.name)
    end
  elseif msg.action == 'notice' then
    if data.text and window and isOpen() then
      if modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
        modules.game_textmessage.displayFailureMessage(tostring(data.text))
      end
      local hint = window.hintLabel
      hint.defaultText = hint.defaultText or hint:getText()
      hint:setText(tostring(data.text))
      hint:setColor('#e3c04f')
      scheduleEvent(function()
        if window and hint:getText() == tostring(data.text) then
          hint:setText(hint.defaultText)
          hint:setColor('#9b8c77')
        end
      end, 6000)
    end
  end
end

-- ---------------------------------------------------------------- window
function claimAll()
  send('claimAll')
end

-- game_howitworks: the ? button and the first-open card belong to the host window now: game_season attaches the
-- 'seasonpass' card whenever the Season Pass tab shows, so this load-later module (it loads before game_howitworks)
-- still gets it (V34).

-- the page shows (the host opens the Season window on it)
local function shown()
  if rowsStale then
    buildRows()
    scheduleEvent(scrollToCurrent, 50)
  end
  if not tickEvent then tick() end
end

-- the page hides (another tab, or the window closed)
local function hidden()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  closeBox()
end

function show()
  if not window then return end
  local h = host()
  if isOpen() then
    shown()
  elseif h and h.openSeason then
    h.openSeason('pass') -- the host's onShow hook runs shown()
  end
end

function hide()
  if isOpen() then host().closeSeason() end
  hidden()
end

function toggle()
  if not window then return end
  if isOpen() then
    hide()
    return
  end
  send('open') -- the server answers with the state (open), which shows the page
end

function openPage(name)
  showPage(name or 'rewards')
  if not isOpen() then send('open') end
end

local function onGameEnd()
  hide()
  state, tiers, tiersAsked, builtSeason, rows = nil, nil, nil, nil, {}
  if window then window.rewardsPage.tierList:destroyChildren() end
end

function init()
  -- the page: built into the Season Pass tab of the Season window (game_season)
  g_ui.importStyle('battlepass')
  local h = host()
  local slot = h and h.seasonPage and h.seasonPage('pass')
  if slot then
    window = g_ui.createWidget('PassContent', slot)
    hooks = {
      onShow = function(viaTab)
        if viaTab then send('open') end
        shown()
      end,
      onHide = hidden,
    }
    h.registerPage('pass', hooks)
  else
    g_logger.warning('[battlepass] the Season window (game_season) has no Season Pass page')
  end
  local names = { { 'rewards', tr('Rewards') }, { 'challenges', tr('Challenges') }, { 'packs', tr('Packs') } }
  for _, n in ipairs(window and names or {}) do
    local tab = g_ui.createWidget('PassTab', window.tabs)
    tab:setText(n[2])
    tab.onClick = function() showPage(n[1]) end
    tabs[n[1]] = tab
  end
  if window then showPage('rewards') end
  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  hide()
  local h = host()
  if hooks and h and h.unregisterPage then pcall(h.unregisterPage, 'pass', hooks) end
  hooks = nil
  if window then
    window:destroy()
    window = nil
  end
  state, tiers = nil, nil
end
