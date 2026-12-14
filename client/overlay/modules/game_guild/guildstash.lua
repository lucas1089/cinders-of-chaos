-- Guild Stash window and its Permissions window (O1006). guild.lua routes the server actions "stash" and "stashClose"
-- here (onStashMessage). The rules of what is shown are in guildstashview.lua (GuildStashView, tested); this file only
-- builds the widgets.
--   client -> server  stash | stashTab {tab} | stashTake {id} | stashPut {pos, itemId, tab} | stashPin {id, on} |
--                     stashMove {id, tab} | stashName {tab, name} | stashPerms {rules, settings}
-- The window opens at the large trunk of the guild hall only; the server answers every action with a fresh "stash".

local STASH_OPCODE = 252
local V = GuildStashView

local stashWin, permsWin
local stashView -- the last payload
local stashItems = {}
local stashTab = 0 -- 0 = All
local prefs = { text = '', cat = 'all', sort = 'name', show = 'all' }
local editRules, editSettings -- the Permissions window's copy
local permsDirty, permsSaving, permsFilling = false, false, false
local newDaysInvalid, newDaysText = false, '0'

local function kit(name, hex)
  local K = rawget(_G, 'ChaosKit')
  return (K and K.color and K.color(name, hex)) or hex
end

local function sendStash(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(STASH_OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function setStatus(text, ok)
  if not stashWin then return end
  stashWin.statusLabel:setText(text or '')
  stashWin.statusLabel:setColor(ok == false and kit('danger.text', '#f07a66') or kit('success', '#5fb35a'))
end

local function ensureStashWindow()
  if stashWin then return stashWin end
  stashWin = g_ui.displayUI('guildstash')
  stashWin:hide()
  stashWin.searchEdit.onTextChange = function(_, text)
    prefs.text = text or ''
    refreshStash()
  end
  for _, s in ipairs(V.SORTS) do stashWin.sortBox:addOption(tr(s.text), s.key) end
  stashWin.sortBox.onOptionChange = function(_, _, data)
    prefs.sort = data or 'name'
    refreshStash()
  end
  for _, s in ipairs(V.SHOWS) do stashWin.showBox:addOption(tr(s.text), s.key) end
  stashWin.showBox.onOptionChange = function(_, _, data)
    prefs.show = data or 'all'
    refreshStash()
  end
  stashWin.categoryBox.onOptionChange = function(_, _, data)
    if stashWin.categoryBox.filling then return end
    prefs.cat = data or 'all'
    refreshStash()
  end
  -- a dragged item from a backpack or an equipment slot: into the tab on show (All: the first tab)
  local function onDrop(_, widget)
    local item = widget and widget.currentDragThing
    if not item or not item.isItem or not item:isItem() or not item:isPickupable() then return false end
    local pos = item:getPosition()
    sendStash('stashPut', V.putData({ x = pos.x, y = pos.y, z = pos.z }, item:getStackPos(), item:getId(), stashTab > 0 and stashTab or 1))
    return true
  end
  stashWin.onDrop = onDrop
  stashWin.itemGrid.onDrop = onDrop
  stashWin.renameEdit.onEnter = function() stashRename() end
  pcall(function() modules.game_howitworks.attach(stashWin, 'guild') end)
  return stashWin
end

local function itemMenu(it, mousePos)
  local acts = V.itemActions(stashView, it)
  if #acts == 0 then return false end
  local menu = g_ui.createWidget('PopupMenu')
  menu:setGameMenu(true)
  for _, a in ipairs(acts) do
    menu:addOption(a.text, function()
      if a.key == 'take' then sendStash('stashTake', { id = it.id })
      elseif a.key == 'pin' or a.key == 'unpin' then sendStash('stashPin', { id = it.id, on = a.key == 'pin' })
      elseif a.key == 'move' then sendStash('stashMove', { id = it.id, tab = a.tab }) end
    end)
  end
  menu:display(mousePos or g_window.getMousePosition())
  return true
end

local function makeCell(parent, it)
  local w = g_ui.createWidget('GuildStashCell', parent)
  if it.c > 0 then w:setItemId(it.c) end
  if it.k > 1 then w:setItemCount(it.k) end
  w:setTooltip(string.format('%d x %s', it.k, it.n) .. (it.w and '' or '\n' .. tr('Your stash rule does not let you take it.')))
  if not it.w then w:setOpacity(0.55) end
  if it.p then g_ui.createWidget('GuildStashPinMark', w) end
  w.onMouseRelease = function(_, mousePos, button)
    if button == MouseRightButton then return itemMenu(it, mousePos) end
    return false
  end
  w.onDoubleClick = function()
    if it.w and stashView and stashView.active then sendStash('stashTake', { id = it.id }) end
    return true
  end
  return w
end

local function fillCategories()
  local box = stashWin.categoryBox
  box.filling = true
  box:clearOptions()
  local opts = V.categoryOptions(stashItems, stashView.categories, stashTab)
  local found = false
  for _, o in ipairs(opts) do
    box:addOption(o.text, o.key)
    if o.key == prefs.cat then found = true end
  end
  if not found then prefs.cat = 'all' end
  for i, o in ipairs(opts) do
    if o.key == prefs.cat then box:setCurrentIndex(i, true) end
  end
  box.filling = false
end

local function fillTabs()
  local col = stashWin.tabColumn
  col:destroyChildren()
  local role = type(stashView.role) == 'table' and stashView.role or {}
  for _, b in ipairs(V.tabButtons(stashView)) do
    local w = g_ui.createWidget('GuildStashTabButton', col)
    if b.kind == 'all' then
      w:setText(tr('All'))
      w:setChecked(stashTab == 0)
      w.onClick = function() selectStashTab(0) end
    elseif b.kind == 'tab' then
      w:setText(string.format('%s (%d)', b.name, b.count))
      w:setChecked(stashTab == b.n)
      w.onClick = function() selectStashTab(b.n) end
    elseif b.kind == 'buy' then
      w:setText('+ ' .. tr('Buy Tab'))
      w:setEnabled(role.buy == true)
      w:setTooltip(tr('One more tab of 50 slots for the whole guild, bought with Chaos Coins in the store (leader, or a vice-leader the leader allows).'))
      w.onClick = function() stashBuyTab() end
    else
      w:setText(tr('Locked'))
      w:setEnabled(false)
    end
  end
end

local function fillPinned()
  local row = stashWin.pinnedRow
  row:destroyChildren()
  local pins = V.pinned(stashItems, stashView.pinMax)
  for _, it in ipairs(pins) do makeCell(row, it) end
  stashWin.pinnedEmpty:setVisible(#pins == 0)
end

local function fillLog()
  local lst = stashWin.logCard.logList
  lst:destroyChildren()
  local lines = type(stashView.log) == 'table' and stashView.log or {}
  if #lines == 0 then
    local w = g_ui.createWidget('GuildStashLogLine', lst)
    w:setText(tr('Nothing yet.'))
  end
  for _, line in ipairs(lines) do
    local w = g_ui.createWidget('GuildStashLogLine', lst)
    w:setText(tostring(line))
  end
end

function refreshStash()
  if not stashWin or not stashView then return end
  local grid = stashWin.itemGrid
  grid:destroyChildren()
  local shown = V.visible(stashItems, { tab = stashTab, text = prefs.text, cat = prefs.cat, show = prefs.show, sort = prefs.sort })
  for _, it in ipairs(shown) do makeCell(grid, it) end
  stashWin.emptyHint:setVisible(#shown == 0)
  if #stashItems > 0 and #shown == 0 then
    stashWin.emptyHint:setText(tr('No item matches the search.'))
  else
    stashWin.emptyHint:setText(tr('Drag items from your backpack here to store them.'))
  end
  local inTab = stashTab == 0 and V.visible(stashItems, {}) or V.visible(stashItems, { tab = stashTab })
  stashWin.tabTitle:setText(V.tabTitle(stashView, stashTab, inTab))
  local role = type(stashView.role) == 'table' and stashView.role or {}
  stashWin.renameButton:setVisible(role.edit == true and stashTab > 0)
end

local function renderStash()
  local w = ensureStashWindow()
  stashItems = V.items(stashView)
  if stashTab > 0 and not V.tabOf(stashView, stashTab) then stashTab = 0 end
  w:setText(V.title(stashView))
  w.roleLabel:setText(V.roleText(stashView.role))
  w.newLabel:setText(V.newText(stashView))
  w.slotsLabel:setText(V.slotsText(stashView.slots))
  w.remainingLabel:setText(V.remainingText(stashView.remaining))
  local role = type(stashView.role) == 'table' and stashView.role or {}
  w.permsButton:setEnabled(true)
  w.permsButton:setTooltip(role.edit and tr('Who may see, put in and take out, by rank, player, item and tab.')
    or tr('Your rights in the Guild Stash.'))
  w.buyButton:setEnabled(role.buy == true)
  if not stashView.active then setStatus(tr('The Guild Stash is locked (no stash upgrade, or the rent is unpaid).'), false) end
  fillCategories()
  fillTabs()
  fillPinned()
  fillLog()
  refreshStash()
end

function selectStashTab(n)
  stashTab = tonumber(n) or 0
  sendStash('stashTab', { tab = stashTab })
  if stashWin then
    stashWin.renameEdit:setVisible(false)
    fillCategories()
    fillTabs()
    refreshStash()
  end
end

function closeStash()
  if stashWin then stashWin:hide() end
  closeStashPerms()
end

function stashClearSearch()
  if not stashWin then return end
  stashWin.searchEdit:setText('')
  prefs.text = ''
  refreshStash()
end

function stashToggleLog()
  if not stashWin then return end
  stashWin.logCard:setVisible(not stashWin.logCard:isVisible())
end

-- Rename shows the name box; a second click (or Enter) sends the name
function stashRename()
  if not stashWin or stashTab <= 0 then return end
  local edit = stashWin.renameEdit
  if not edit:isVisible() then
    local t = V.tabOf(stashView, stashTab)
    edit:setText(V.trim(t and t.name))
    edit:setVisible(true)
    edit:focus()
    return
  end
  sendStash('stashName', { tab = stashTab, name = edit:getText() })
  edit:setVisible(false)
end

function stashBuyTab()
  local name = stashView and stashView.store or 'Storage & Slots'
  local shop = modules.game_shop
  if shop and shop.openCategory then
    pcall(shop.openCategory, name)
  elseif shop and shop.toggle then
    pcall(shop.toggle)
  end
end

-- ------------------------------------------------------------ permissions

local function markEdited()
  -- A reply to an earlier save must not discard edits made while it was in flight.
  if not permsFilling then permsDirty, permsSaving = true, false end
end

local function comboPick(box, options, match)
  box:clearOptions()
  local pick = 1
  for i, o in ipairs(options) do
    box:addOption(o.text, i)
    if match(o) then pick = i end
  end
  if #options > 0 then box:setCurrentIndex(pick, true) end
end

local function fillPerms()
  if not permsWin or not stashView then return end
  permsFilling = true
  local lst = permsWin.rulesList
  lst:destroyChildren()
  local role = type(stashView.role) == 'table' and stashView.role or {}
  local scopes = V.scopeOptions(stashView.categories, stashItems)
  local access = V.accessOptions(stashView)
  for _, row in ipairs(V.permRows(stashView, editRules)) do
    local w = g_ui.createWidget('GuildPermRow', lst)
    local editable = not row.default and V.canEditRule(stashView, row)
    local r = row.index and editRules[row.index]
    if row.default or not editable then
      w.who:setVisible(false)
      w.whoText:setVisible(true)
      w.whoText:setText(V.whoText(row, stashView.members))
    else
      local whos = V.whoOptions(r.who, stashView.members, role.rank)
      -- Display the stored player even when outside the current page of members.
      if r.who == 'player' and not V.memberOnPage(stashView.members, r.whoId) then
        whos[#whos + 1] = { whoId = r.whoId, text = V.whoText(row, stashView.members) }
      end
      comboPick(w.who, whos, function(o) return o.whoId == r.whoId end)
      w.who.onOptionChange = function(_, _, i)
        local o = whos[i]
        if o then
          r.whoId = o.whoId
          markEdited()
        end
      end
    end
    comboPick(w.applies, scopes, function(o) return o.scope == row.scope and (o.scopeId == nil or o.scopeId == row.scopeId) end)
    comboPick(w.access, access, function(o) return o.tab == (row.tab or 0) end)
    w.view:setChecked(row.view == true)
    w.deposit:setChecked(row.deposit == true)
    w.withdraw:setChecked(row.withdraw == true)
    local limText = r and r.limitText ~= nil and r.limitText or (row.limit and row.limit >= 0 and tostring(row.limit) or '')
    w.limit:setText(limText)
    for _, id in ipairs({ 'applies', 'access', 'view', 'deposit', 'withdraw', 'limit' }) do w[id]:setEnabled(editable) end
    w.remove:setVisible(editable)
    if editable then
      w.applies.onOptionChange = function(_, _, i)
        local o = scopes[i]
        if o then
          r.scope, r.scopeId = o.scope, o.scopeId
          markEdited()
        end
      end
      w.access.onOptionChange = function(_, _, i)
        local o = access[i]
        if o then
          r.tab = o.tab
          markEdited()
        end
      end
      w.view.onCheckChange = function(_, on)
        r.view = on
        markEdited()
      end
      w.deposit.onCheckChange = function(_, on)
        r.deposit = on
        markEdited()
      end
      w.withdraw.onCheckChange = function(_, on)
        r.withdraw = on
        markEdited()
      end
      w.limit.onTextChange = function(_, text)
        r.limitText = text
        local n = V.parseLimit(text, 1000)
        if n then
          r.limit = n
          r.limitInvalid = false
        else
          r.limitInvalid = true
        end
        markEdited()
      end
      w.remove.onClick = function()
        table.remove(editRules, row.index)
        markEdited()
        fillPerms()
      end
    end
  end
  permsWin.addRank:setEnabled(role.edit == true)
  permsWin.addPlayer:setEnabled(role.edit == true)
  permsWin.saveButton:setEnabled(role.edit == true)
  permsWin.viceEdit:setChecked(editSettings.viceEdit == true)
  permsWin.viceEdit:setEnabled(role.settings == true)
  permsWin.newDays:setText(newDaysText)
  permsWin.newDays:setEnabled(role.settings == true)
  permsFilling = false
end

function openStashPerms()
  if not stashView then return end
  if not permsWin then
    permsWin = g_ui.displayUI('guildstash_perms')
    permsWin.viceEdit.onCheckChange = function(_, on)
      if editSettings then editSettings.viceEdit = on end
      markEdited()
    end
    permsWin.newDays.onTextChange = function(_, text)
      newDaysText = text
      local n = V.parseDays(text, 30)
      if editSettings and n then
        editSettings.newDays = n
        newDaysInvalid = false
      else
        newDaysInvalid = true
      end
      markEdited()
    end
  end
  editRules = V.rules(stashView)
  local s = type(stashView.settings) == 'table' and stashView.settings or {}
  editSettings = { viceEdit = s.viceEdit == true, newDays = tonumber(s.newDays) or 0 }
  permsDirty, permsSaving = false, false
  newDaysInvalid, newDaysText = false, tostring(editSettings.newDays)
  permsWin.permStatus:setText('')
  fillPerms()
  permsWin:show()
  permsWin:raise()
  permsWin:focus()
end

function closeStashPerms()
  if permsWin then permsWin:hide() end
end

function stashAddRule(kind)
  if not permsWin or not editRules then return end
  local role = type(stashView.role) == 'table' and stashView.role or {}
  local first = V.whoOptions(kind, stashView.members, role.rank)[1]
  if not first then
    permsWin.permStatus:setText(tr('No member to give a rule to.'))
    return
  end
  -- a vice-leader starts a rule for members only
  local whoId = first.whoId
  if (tonumber(role.rank) or 1) < 3 and kind == 'rank' then whoId = 1 end
  editRules[#editRules + 1] = V.newRule(kind, whoId)
  markEdited()
  fillPerms()
end

function saveStashPerms()
  if not permsWin or not editRules then return end
  for _, r in ipairs(editRules) do
    if r.limitInvalid then
      permsWin.permStatus:setText(tr('Enter a whole number or leave empty for unlimited.'))
      permsWin.permStatus:setColor(kit('danger.text', '#f07a66'))
      return
    end
  end
  if newDaysInvalid then
    permsWin.permStatus:setText(tr('Enter a whole number of days (0 or more).'))
    permsWin.permStatus:setColor(kit('danger.text', '#f07a66'))
    return
  end
  local payload, err = V.permsPayload(editRules, editSettings, 60)
  if not payload then
    permsWin.permStatus:setText(err or '')
    permsWin.permStatus:setColor(kit('danger.text', '#f07a66'))
    return
  end
  permsSaving = true
  sendStash('stashPerms', payload)
  permsWin.permStatus:setText(tr('Saving...'))
  permsWin.permStatus:setColor(kit('text.muted', '#9b8c77'))
end

-- ------------------------------------------------------------ server messages (from guild.lua)

-- action "stash" (data = the payload), "stashClose" {text}, and the "message" that follows a stash action
function onStashMessage(action, data)
  data = type(data) == 'table' and data or {}
  if action == 'stash' then
    for _, k in ipairs({ 'role', 'slots', 'settings' }) do
      if type(data[k]) ~= 'table' then data[k] = nil end
    end
    stashView = data
    local wasOpen = stashWin and stashWin:isVisible()
    if data.open and tonumber(data.tab) then stashTab = math.max(0, math.floor(tonumber(data.tab))) end
    renderStash()
    if data.open or wasOpen then
      stashWin:show()
      stashWin:raise()
      if data.open then stashWin:focus() end
    end
    if permsWin and permsWin:isVisible() and not permsDirty then
      editRules = V.rules(stashView)
      local s = type(stashView.settings) == 'table' and stashView.settings or {}
      editSettings = { viceEdit = s.viceEdit == true, newDays = tonumber(s.newDays) or 0 }
      newDaysInvalid, newDaysText = false, tostring(editSettings.newDays)
      fillPerms()
    end
  elseif action == 'stashClose' then
    if stashWin and stashWin:isVisible() then
      stashWin:hide()
      local t = tostring(data.text or '')
      if t ~= '' and modules.game_textmessage and modules.game_textmessage.displayFailureMessage then
        pcall(modules.game_textmessage.displayFailureMessage, t)
      end
    end
    closeStashPerms()
  elseif action == 'message' then
    if stashWin and stashWin:isVisible() then setStatus(tostring(data.text or ''), data.ok ~= false) end
    if permsWin and permsWin:isVisible() then
      permsWin.permStatus:setText(tostring(data.text or ''))
      permsWin.permStatus:setColor(data.ok ~= false and kit('success', '#5fb35a') or kit('danger.text', '#f07a66'))
    end
    if permsSaving and data.source == 'stashPerms' then
      permsSaving = false
      if data.ok == true then permsDirty = false end
    end
  end
end

function isStashOpen()
  return stashWin ~= nil and stashWin:isVisible()
end

function terminateStash()
  if permsWin then permsWin:destroy() permsWin = nil end
  if stashWin then stashWin:destroy() stashWin = nil end
  stashView, stashItems, stashTab, editRules, editSettings = nil, {}, 0, nil, nil
  permsDirty, permsSaving, permsFilling, newDaysInvalid, newDaysText = false, false, false, false, '0'
end
