-- Pets page of the Wardrobe (game_outfitextras hosts it since UI revamp batch 12): the pets the character owns (level, XP, abilities), summon / dismiss / rename, and how to get the
-- others. Server: server/data/scripts/chaos/pets.lua, extended opcode 254 (JSON {action, data}).
--   server -> client  state {open, pets, catalog, active, out, rest, zone, cooldowns, maxLevel, secondAt}  (petsview.lua)
--                     xp {species, level, xp, into, need, pct}                    (a kill while the page is open)
--   client -> server  open | get | close | summon {species} | dismiss | rename {species, name}
-- The top menu (Character > Pets) calls toggle(). The Wardrobe's look preview (host.wardrobePreview()) shows the pet,
-- touched only while this page is shown.

local OPCODE = 254
local V = PetsView

local window -- the Pets page (PetsPage) inside the Wardrobe
local hooks
local state
local entries = {}
local selected
local rowWidgets = {}
local refreshEvent

-- the Wardrobe of game_outfitextras hosts the page and its look preview
local function host() return modules.game_outfitextras end
local function isOpen()
  local h = host()
  return window ~= nil and h ~= nil and h.isWardrobeOpen ~= nil and h.isWardrobeOpen('pets') or false
end

local function pv()
  if not isOpen() then return nil end
  local h = host()
  return h.wardrobePreview and h.wardrobePreview() or nil
end

-- a pet is drawn alone (it has no wearer: the panel's Simple figure box is off for it)
local function petOption(e)
  return e and (tonumber(e.look) or 0) > 0 and { kind = 'subject', look = tonumber(e.look) } or nil
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function setOutfit(widget, look)
  if widget and look and look > 0 then
    widget:setOutfit({ type = look })
  end
end

-- ---------------------------------------------------------------- detail
local function showDetail()
  if not window then return end
  local d = window.detail
  local e = V.find(entries, selected)
  d:setVisible(e ~= nil)
  if not e then return end
  setOutfit(d.creature, e.look)
  local preview = pv()
  if preview then preview:setOption(petOption(e)) end
  d.nameLabel:setText(V.titleText(e))
  d.speciesLabel:setText(e.owned and (e.speciesName .. ((e.pet and e.pet.element) and ('  -  ' .. e.pet.element) or ''))
    or tr('Not owned yet'))
  d.xpBar:setVisible(e.owned)
  if e.owned and e.pet then
    d.xpBar:setPercent(tonumber(e.pet.pct) or 0)
    d.xpBar:setText(V.xpText(e.pet))
  end
  d.abilities:destroyChildren()
  for _, line in ipairs(V.abilityLines(e, state and state.secondAt)) do
    local w = g_ui.createWidget('PetAbility', d.abilities)
    w.title:setText(line.title)
    w.text:setText(line.lockText and (line.text .. '  ' .. line.lockText) or line.text)
    if line.locked then
      w.title:setColor('#9b8c77') -- text.muted
      w.text:setColor('#5e5348') -- text.disabled
    end
  end
  d.howLabel:setText(e.owned and '' or (tr('How to get it:') .. ' ' .. e.how))
  local b = V.buttons(e, state)
  d.summonButton:setEnabled(b.summon)
  d.dismissButton:setEnabled(b.dismiss)
  d.renameButton:setEnabled(b.rename)
  d.nameEdit:setEnabled(b.rename)
  d.nameEdit:setVisible(b.rename)
  d.renameButton:setVisible(b.rename)
end

local function selectEntry(key)
  if window and key ~= selected then window.detail.nameEdit:setText('') end
  selected = key
  for k, w in pairs(rowWidgets) do
    if k == key then w:focus() end
  end
  showDetail()
end

-- the order of the rows; the list is only rebuilt when it changes (a refresh keeps the scroll position)
local function signature(list)
  local keys = {}
  for _, e in ipairs(list) do keys[#keys + 1] = e.key .. (e.owned and '+' or '-') end
  return table.concat(keys, ',')
end
local shownSignature

-- ---------------------------------------------------------------- list
local function showList()
  if not window then return end
  entries = V.entries(state)
  local wanted = V.pick(entries, selected, state and state.active)
  if signature(entries) == shownSignature then
    for _, e in ipairs(entries) do
      local row = rowWidgets[e.key]
      if row then
        row.name:setText(V.rowText(e))
        row.sub:setText(V.rowSub(e, state))
      end
    end
    window.statusLabel:setText(V.statusText(state))
    selectEntry(wanted)
    return
  end
  shownSignature = signature(entries)
  window.petList:destroyChildren()
  rowWidgets = {}
  for _, e in ipairs(entries) do
    local row = g_ui.createWidget('PetRow', window.petList)
    -- the look's own size, centred in the cell (as game_lootfilter): a 1x1 pet stays 1:1 instead of being shrunk with
    -- the 2x2 frame into a speck (UI tour 2026-12-10: only the two whelps could be seen); a large look is scaled down
    pcall(row.creature.setOldScaling, row.creature, true)
    pcall(row.creature.setCenter, row.creature, true)
    setOutfit(row.creature, e.look)
    row.name:setText(V.rowText(e))
    row.sub:setText(V.rowSub(e, state))
    if not e.owned then
      row.name:setColor('#9b8c77') -- text.muted
      row.creature:setOpacity(0.6) -- dimmed, still readable on the dark row
    end
    local key = e.key
    row.onClick = function() selectEntry(key) end
    row.onHoverChange = function(_, hovered)
      local preview = pv()
      if not preview then return end
      if hovered then preview:setHover(petOption(e)) else preview:clearHover() end
    end
    rowWidgets[key] = row
  end
  window.statusLabel:setText(V.statusText(state))
  selectEntry(wanted)
end

-- ---------------------------------------------------------------- actions (buttons in pets.otui)
-- for the Outfit page of the Wardrobe (game_outfitextras): the state, a fresh one without opening this page, and a
-- summon by species (the pet's choice there is applied with Apply)
function getState()
  return state
end

function requestState()
  if g_game.isOnline() then send('get') end
end

function summonSpecies(species)
  if type(species) == 'string' and species ~= '' then send('summon', { species = species }) end
end

local function notifyExtras()
  local m = modules.game_outfitextras
  if m and type(m.onData) == 'function' then
    local ok, err = pcall(m.onData, 'pets')
    if not ok then g_logger.warning('[pets] outfit extras: ' .. tostring(err)) end
  end
end

function summonSelected()
  if selected then send('summon', { species = selected }) end
end

function dismiss()
  send('dismiss')
end

function renameSelected()
  if not window or not selected then return end
  local name = V.cleanName(window.detail.nameEdit:getText())
  if name then send('rename', { species = selected, name = name }) end
end

-- ---------------------------------------------------------------- protocol
local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then
    g_logger.error('[pets] invalid JSON: ' .. tostring(msg))
    return
  end
  local data = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'state' then
    state = data
    showList()
    if data.open then show() end
    notifyExtras()
  elseif msg.action == 'xp' then
    if state and V.applyXp(state, data) then
      local e = V.find(V.entries(state), data.species)
      local row = rowWidgets[data.species]
      if row and e then row.sub:setText(V.rowSub(e, state)) end
      if selected == data.species then
        entries = V.entries(state)
        showDetail()
      end
    end
  end
end

-- cooldowns count down on the server; while the page is open ask for a fresh state now and then
local function scheduleRefresh()
  if refreshEvent then removeEvent(refreshEvent) end
  refreshEvent = scheduleEvent(function()
    refreshEvent = nil
    if isOpen() then
      send('get')
      scheduleRefresh()
    end
  end, 3000)
end

-- ---------------------------------------------------------------- page
function show()
  if not window then return end
  local h = host()
  if h and h.openWardrobe then h.openWardrobe('pets') end
  showDetail() -- the pet on the shared preview
  scheduleRefresh()
end

-- closes the Wardrobe when it shows this page (the page's onHide tells the server)
function hide()
  local h = host()
  if isOpen() and h.closeWardrobe then h.closeWardrobe() end
end

function toggle()
  if not window then return end
  if isOpen() then
    hide()
    return
  end
  send('open')
end

local function onGameEnd()
  state, entries, selected, rowWidgets, shownSignature = nil, {}, nil, {}, nil
  if window then window.petList:destroyChildren() end
end

function init()
  -- the page: built into the Pets tab of the Wardrobe (game_outfitextras attaches the ? button of the tab)
  pcall(g_ui.importStyle, 'pets')
  local h = host()
  local slot = h and h.wardrobePage and h.wardrobePage('pets')
  local ok, ui = false, 'no Wardrobe page'
  if slot then ok, ui = pcall(g_ui.createWidget, 'PetsPage', slot) end
  if ok and ui then
    window = ui
    window.detail.nameEdit.onKeyPress = function(widget, keyCode)
      if keyCode == KeyEnter then
        renameSelected()
        return true
      end
      return false
    end
    hooks = {
      onShow = function(viaTab)
        if viaTab then
          if g_game.isOnline() then send('open') end
        else
          showDetail()
        end
      end,
      onHide = function()
        if refreshEvent then removeEvent(refreshEvent) end
        refreshEvent = nil
        if g_game.isOnline() then send('close') end
      end,
    }
    h.registerPage('pets', hooks)
  else
    g_logger.warning('[pets] page not loaded: ' .. tostring(ui))
  end
  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameEnd = onGameEnd })
end

function terminate()
  disconnect(g_game, { onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  if refreshEvent then removeEvent(refreshEvent) end
  refreshEvent = nil
  local h = host()
  if hooks and h and h.unregisterPage then pcall(h.unregisterPage, 'pets', hooks) end
  hooks = nil
  if window then
    window:destroy()
    window = nil
  end
  state, entries, rowWidgets, shownSignature = nil, {}, {}, nil
end
