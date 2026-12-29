-- The Crafting window (UI revamp batch 7 "Crafting", audit H11): one kit window with the tabs Forge / Salvage / Recipe
-- Cube / Guide (crafting.otui). This file is the host of the pages (craftPage(key) gives a module the page it fills,
-- registerPage(key, {onShow, onHide}) tells it when the page opens and closes, openCrafting(key, quiet) shows it) and
-- draws the Salvage page: the item on the bench, the gear of the backpack, recent crafts, shards, salvage and the shard
-- recipes. The Forge page is forge.lua (the bench: every orb action), the Guide page craftguide.lua, the Recipe Cube page
-- game_craftcube. The bench is optional: every orb also works by "Use with" on the item.
-- Server: server/data/scripts/chaos/crafting.lua and data/lib/chaos_crafting.lua, extended opcode 232 (JSON).
--   server -> client  info {orbs = [{key, id, clientId, name, text, keyText}], reasons = {code -> text}} (when the bench opens;
--                            the engine drops a message above 8192 bytes, so the texts that never change come once)
--                     state {open, counts = {orb key -> count}, item = {path, clientId,
--                            name, kind, rarity, rarityName, level, maxTier, mods = [{group, text, tier, side, lo,
--                            hi}] (prefixes first), prefixes = {n, max}, suffixes = {n, max}, maxMods, rewards, unique,
--                            orbs = {key -> ""|reason code}, preview = {key -> text},
--                            sockets = {count, max, list = [{index, id, clientId, name, text, color, cost}]}, sig} | nil,
--                            items = [{path, id, clientId, name, rarity, rarityName, unique, key}],
--                            history = [{time, orb, item, text}]}
--                     result {ok, orb, text}
--   client -> server  open | select {path, id} | select {pos, clientId} | apply {orb, path, id, sig, mod} |
--                     gem {op = "remove"|"shatter", socket, path, id, sig} | clear
-- Modifier rows (item.mods[i] = {key, text, tier, side, lo, hi, bound, power, group}) are clickable: the orbs that are aimed
-- at one modifier (item.pick = {orb key -> [modifier keys]}: Binding, Excision, Reforging) are enabled once you picked
-- one of those, and send it as `mod`. A right-click on a modifier row opens its page in the Codex (game_codex). item.quality / qualityCap fill the quality bar, item.ruined, item.corrupted and item.binds show in
-- the header.
-- Sockets (gems, server data/lib/chaos_gems.lua) are listed under the modifiers: a gem can be taken out for gold
-- (Remove, it comes back) or destroyed (Shatter); socketing and combining are done by Use with on the gem.
-- Salvage tab (server data/scripts/chaos/salvage.lua, same opcode): state.salvage = {installed, shardClientId,
-- shardName, shards, rarityNames, rarityIds, recipes = [{key, name, clientId, cost, count, back, input, inputName, have}] (input,
-- inputName, have: a shard recipe, Ember / Crown Shards -> their orb; recipeview.lua), bags = [{path, name}], batch = {bag,
-- maxRarity, count, shards, orbs, capped, cap, skipped, sig, paths}, mode}; state.items[i].locked, state.item.locked,
-- state.item.salvage = {ok, why, shards, orbChance}. Client -> server: salvage {path, id, sig} | lock {path, id, on} |
-- salvageScope {bag, maxRarity, mode} | salvageBatch {bag, maxRarity, sig} | combine {key, count} | recycle {key, count}.
-- The server checks everything (orb owned, item in the backpack, orb fits the item, no uniques); the buttons here only
-- mirror its answer. The top menu (Trade > Shop > Crafting Bench, Trade > Craft > Salvage) calls toggle() and
-- openSalvage(): the Forge and the Salvage tab.
-- Long texts are never cut at the window edge: they wrap (crafting.otui CraftWrapLabel) and the row or box around them
-- takes the height (followHeight); the lists scroll; tooltips are broken into lines (tipText, SupportsText.wrap of
-- game_spellsupports/supportstext.lua); only the status line has a cap (RESULT_LINES, the rest in its tooltip).

local OPCODE = 232

-- rarity by id (names from the server): 1 Common, 2 Uncommon, 3 Magic, 4 Rare, 5 Legendary, 10 Divine; an item saved before
-- the seven rarities may carry 6 .. 9 (they became Legendary) or 11 .. 15 (Divine): the colour of the rarity they became
local RARITY_COLOR = {
  '#c8c8c8', '#5ccf5c', '#4a90ff', '#a35cf0', '#ffd040', '#ffd040', '#ffd040', '#ffd040', '#ffd040',
  '#c8e8ff', '#c8e8ff', '#c8e8ff', '#c8e8ff', '#c8e8ff', '#c8e8ff'
}
local RARITY_ID_FALLBACK = { 1, 2, 3, 4, 5, 10 } -- the ids of the six names when an older server sends no rarityIds
-- every colour is a kit token (client/tools/gen_ui_kit.py): text, muted, the meaning colours, the item tints
local GROUP_COLOR = { absorb = '#5c93d9', skill = '#5fb35a', special = '#e3c04f', single = '#e3c04f', element = '#ec8233',
  chaos = '#e080d0', rift = '#b48cff' }
local POWER_COLOR = '#e07b24' -- legendary powers
local KEY_COLOR = '#b48cff' -- Rift Keys
local TEXT, MUTED, OFF, BAD, GOOD = '#f0e4d0', '#9b8c77', '#5e5348', '#f07a66', '#5fb35a'

local window       -- the Crafting window (the host of the pages)
local bench        -- its Salvage page
local state        -- last state from the server
local info         -- the orbs and the reason texts (server "info")
local updatingUi = false -- filling the salvage combo boxes: no requests
local confirmBox -- the "salvage all" confirmation
local batchPaths -- path -> true for the items the "salvage all" preview takes
local RESULT_LINES = 4 -- the status line wraps over at most this many lines

-- the text helpers of the spell supports window (shorten at a word, wrap at spaces); plain text without them
local okText, Text = pcall(dofile, '/modules/game_spellsupports/supportstext.lua')
if not okText or type(Text) ~= 'table' then Text = nil end

-- ---------------------------------------------------------------- helpers
local function send(action, data)
  local protocol = g_game.getProtocolGame()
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
local function rows(value)
  local out = {}
  if type(value) == 'table' then
    for _, v in ipairs(value) do
      if type(v) == 'table' then out[#out + 1] = v end
    end
  end
  return out
end

local function rarityColor(r)
  return RARITY_COLOR[tonumber(r) or 0] or TEXT
end

local function short(n)
  n = tonumber(n) or 0
  if formatShortNumber then return formatShortNumber(n) end
  return tostring(n)
end

-- tooltips do not wrap: long lines are broken here
local TIP_CHARS = 64
local function tipText(text)
  text = tostring(text or '')
  if not Text then return text end
  local out = {}
  for line in (text .. '\n'):gmatch('(.-)\n') do
    local lead = line:match('^%s*')
    out[#out + 1] = lead .. Text.wrap(line, TIP_CHARS - #lead, lead .. '  ')
  end
  return table.concat(out, '\n')
end

local function setTip(widget, text)
  if text and text ~= '' then
    widget:setTooltip(tipText(text))
  else
    widget:removeTooltip()
  end
end

-- the box (a row, a panel) ends `bottom` pixels below its child, at least `minHeight` high; the child is a wrapping
-- label or a stack of them that changes its height with its text and width
local function followHeight(box, child, bottom, minHeight)
  local function fit()
    if box:isDestroyed() or child:isDestroyed() then return end
    local h = child:getY() + child:getHeight() - box:getY() + (bottom or 0)
    h = math.max(minHeight or 0, h)
    if h ~= box:getHeight() then box:setHeight(h) end
  end
  connect(child, { onGeometryChange = fit })
  fit()
end

-- a one-line label in a fixed cell: the text, shortened at a word with "..." when it is wider than the label (the
-- caller puts the whole text in a tooltip); refitted when the label is resized
local function fitText(label, text)
  label.fitText = tostring(text or '')
  local function refit()
    if label:isDestroyed() then return end
    local full = label.fitText or ''
    local width = label:getWidth() - label:getPaddingLeft() - label:getPaddingRight()
    if not Text or width <= 1 then
      label:setText(full)
      return
    end
    label:setText((Text.shorten(full, function(candidate)
      label:setText(candidate)
      return label:getTextSize().width <= width
    end)))
  end
  if not label.fitHooked then
    label.fitHooked = true
    connect(label, { onGeometryChange = refit })
  end
  refit()
end

-- the status line: wrapped, at most RESULT_LINES lines; a longer text ends with "..." and is whole in the tooltip
local function fitResult()
  local label = bench and bench.resultLabel
  if not label then return end
  local full = label.fullText or ''
  label.fitWidth = label:getWidth()
  if label:getWidth() <= 1 then
    label:setText(full)
    return
  end
  label:setText(tr('Ag'))
  local maxHeight = label:getTextSize().height * RESULT_LINES
  local text, cut = full, false
  if Text then
    text, cut = Text.shorten(full, function(candidate)
      label:setText(candidate)
      return label:getTextSize().height <= maxHeight
    end)
  end
  label:setText(text)
  label:setHeight(math.max(22, label:getTextSize().height + 2))
  setTip(label, cut and full or '')
end

local function setResult(text, ok)
  if not bench then return end
  bench.resultLabel.fullText = text or ''
  bench.resultLabel:setColor(ok == false and BAD or GOOD)
  fitResult()
end

-- ---------------------------------------------------------------- sockets
local function gold(n)
  n = tonumber(n) or 0
  if n >= 1000000 then return string.format('%.1fM', n / 1000000) end
  if n >= 1000 then return string.format('%dk', math.floor(n / 1000)) end
  return tostring(n)
end

local function showSockets(item)
  local s = type(item.sockets) == 'table' and item.sockets or nil
  local count = s and tonumber(s.count) or 0
  if not s or (count == 0 and (tonumber(s.max) or 0) == 0) then return end
  local filled = 0
  for _, row in ipairs(list(s.list)) do
    if (tonumber(row.id) or 0) > 0 then filled = filled + 1 end
  end
  local head = g_ui.createWidget('CraftModLabel', bench.modList)
  head:setColor(TEXT)
  if count == 0 then
    head:setText(tr('No sockets (an Orb of Sockets gives up to %d)', tonumber(s.max) or 0))
    return
  end
  head:setText(tr('Sockets: %d / %d', filled, count))
  for _, row in ipairs(list(s.list)) do
    local w = g_ui.createWidget('CraftSocketRow', bench.modList)
    local id = tonumber(row.id) or 0
    local index = row.index
    if id > 0 then
      w.icon:setItemId(tonumber(row.clientId) or 0)
      w.name:setText(row.name or '?')
      w.name:setColor(row.color or TEXT)
      w.text:setText(row.text or '')
      setTip(w, tr('%s\n%s', row.name or '', row.text or ''))
      w.removeButton:setText(gold(row.cost))
      setTip(w.removeButton, tr('Take the gem out for %d gold (bank first, then the backpack). It comes back to you.', tonumber(row.cost) or 0))
      w.shatterButton:setTooltip(tr('Take the gem out for free: it is destroyed.'))
      w.removeButton.onClick = function()
        w.removeButton:setEnabled(false)
        send('gem', { op = 'remove', socket = index, path = item.path, id = item.id, sig = item.sig })
      end
      w.shatterButton.onClick = function()
        w.shatterButton:setEnabled(false)
        send('gem', { op = 'shatter', socket = index, path = item.path, id = item.id, sig = item.sig })
      end
    else
      w.icon:setVisible(false)
      w.name:setText(tr('Empty socket'))
      w.name:setColor(MUTED)
      w.text:setText(tr('Use a gem with the item to fill it'))
      w.text:setColor(OFF)
      w.removeButton:setVisible(false)
      w.shatterButton:setVisible(false)
    end
    followHeight(w, w.text, 2, 32)
  end
end

-- ---------------------------------------------------------------- item panel
local function modByKey(item, key)
  if not item or not key then return nil end
  for _, m in ipairs(list(item.mods)) do
    if m.key == key then return m end
  end
  return nil
end

local function showQuality(item)
  local bar = bench.qualityBar
  local q = item and tonumber(item.quality) or 0
  local cap = item and tonumber(item.qualityCap) or 0
  if not item or cap <= 0 then
    bar:setVisible(false)
    return
  end
  bar:setVisible(true)
  bar:setPercent(math.floor(100 * q / cap))
  bar:setText(tr('Quality +%d%% / %d%%', q, cap))
  setTip(bar, tr('Item quality: every modifier value is multiplied by it. A Whetstone adds 1%% (up to %d%%).', cap))
end

local function showItem(item)
  bench.modList:destroyChildren()
  bench.lockButton:setVisible(item ~= nil)
  showQuality(item)
  if item then
    bench.lockButton:setText(item.locked and tr('Unlock') or tr('Lock'))
    setTip(bench.lockButton, item.locked and tr('Locked: it cannot be sold, salvaged or thrown away. Click to unlock.')
      or tr('Lock the item: it cannot be sold, salvaged or thrown away.'))
  end
  if not item then
    bench.itemSlot:setItemId(0)
    bench.itemName:setText(tr('Empty bench'))
    bench.itemName:setColor(TEXT)
    bench.itemRarity:setText('')
    bench.itemSlots:setText('')
    bench.emptyHint:setVisible(true)
    return
  end
  bench.emptyHint:setVisible(false)
  bench.itemSlot:setItemId(tonumber(item.clientId) or 0)
  bench.itemName:setText(item.name or '?')
  local rarity = tonumber(item.rarity) or 0
  bench.itemName:setColor(rarity > 0 and rarityColor(rarity) or TEXT)
  bench.itemRarity:removeTooltip()
  if item.kind == 'riftkey' and item.waystone then
    bench.itemName:setColor(KEY_COLOR)
    bench.itemRarity:setText(tr('%s, tier %d (monster level %d)', tr(item.rarityName or 'Normal Waystone'),
      tonumber(item.tier) or 0, tonumber(item.level) or 0))
    bench.itemRarity:setColor(KEY_COLOR)
    setTip(bench.itemRarity, item.rewards and tr('Rewards: %s', item.rewards) or '')
  elseif item.kind == 'riftkey' then
    bench.itemName:setColor(KEY_COLOR)
    bench.itemRarity:setText(tr('Rift Key, tier %d (level %d+)', tonumber(item.tier) or 0, tonumber(item.level) or 0))
    bench.itemRarity:setColor(KEY_COLOR)
    setTip(bench.itemRarity, item.rewards and tr('Rewards: %s', item.rewards) or '')
  elseif item.unique then
    bench.itemRarity:setText(tr('Unique item: orbs cannot change it'))
    bench.itemRarity:setColor('#e07b24')
  elseif rarity > 0 then
    bench.itemRarity:setText(tr('%s, item level %d', item.rarityName or '?', tonumber(item.level) or 0)
      .. (item.maxTier and tr(' (up to T%d)', tonumber(item.maxTier) or 0) or '')
      .. (item.ruined and tr('  RUINED') or '') .. (item.corrupted and tr('  CORRUPTED') or ''))
    bench.itemRarity:setColor((item.ruined or item.corrupted) and BAD or rarityColor(rarity))
  else
    bench.itemRarity:setText(tr('Normal item'))
    bench.itemRarity:setColor(TEXT)
  end
  local mods = rows(item.mods)
  local pre, suf = item.prefixes, item.suffixes
  if rarity > 0 and type(pre) == 'table' and type(suf) == 'table' then
    local binds = type(item.binds) == 'table' and item.binds or nil
    bench.itemSlots:setText(tr('Modifiers %d/%d (prefixes %d/%d, suffixes %d/%d', #mods, tonumber(item.maxMods) or 0,
      tonumber(pre[1]) or 0, tonumber(pre[2]) or 0, tonumber(suf[1]) or 0, tonumber(suf[2]) or 0)
      .. (binds and tr(', bound %d/%d', tonumber(binds[1]) or 0, tonumber(binds[2]) or 0) or '') .. ')')
    setTip(bench.itemSlots, tr('Modifiers on the item / the most it can have; prefixes, suffixes and bound modifiers the same way.'))
  elseif rarity > 0 or item.kind == 'riftkey' then
    bench.itemSlots:removeTooltip()
    bench.itemSlots:setText(tr('Modifiers: %d / %d', #mods, tonumber(item.maxMods) or 0))
  else
    bench.itemSlots:removeTooltip()
    bench.itemSlots:setText(#mods > 0 and tr('Modifiers: %d', #mods) or tr('No modifiers'))
  end
  local side
  for _, m in ipairs(mods) do
    if m.side and m.side ~= side then
      side = m.side
      local head = g_ui.createWidget('CraftModLabel', bench.modList)
      head:setText(side == 'implicit' and tr('Corrupted implicit') or (side == 'prefix' and tr('Prefixes') or tr('Suffixes')))
      head:setColor(side == 'implicit' and BAD or MUTED)
    end
    local row = g_ui.createWidget('CraftModRow', bench.modList)
    local text = m.short or m.text or ''
    if m.tier then
      text = string.format('T%d  %s', tonumber(m.tier) or 0, text)
      if m.lo and m.hi then
        text = text .. (m.lo == m.hi and string.format('  [%d]', m.lo) or string.format('  [%d-%d]', m.lo, m.hi))
      end
    end
    row.text:setText(text)
    row.text:setColor(m.implicit and BAD or (m.power and POWER_COLOR or GROUP_COLOR[m.group] or TEXT))
    row.mark:setText(m.bound and tr('bound') or '')
    row.modKey = m.key
    -- game_codex loads on first use (autoload: false): a known module is enough for the tip
    local codexKnown = modules.game_codex or (g_modules and g_modules.getModule and g_modules.getModule('game_codex'))
    local codexTip = codexKnown and tr('Right-click: its page in the Codex.') or nil
    if m.power then
      setTip(row, (m.text or '') .. '\n' .. tr('Legendary power: it changes what your character does.') .. (codexTip and '\n' .. codexTip or ''))
    elseif m.bound then
      setTip(row, tr('Bound: the orbs that change modifiers leave it alone. Only an Orb of Erasure frees it.') .. (codexTip and '\n' .. codexTip or ''))
    elseif codexTip then
      setTip(row, codexTip)
    end
    followHeight(row, row.text, 2, 18)
    row.modGroup = m.group
    row.onMouseRelease = function(self, mousePos, button)
      -- right-click: the modifier's page in the Codex (game_codex)
      if button == MouseRightButton and self:containsPoint(mousePos) and self.modKey then
        if not modules.game_codex and g_modules and g_modules.ensureModuleLoaded then pcall(g_modules.ensureModuleLoaded, 'game_codex') end
        local codex = modules.game_codex
        return codex and codex.openModifier and codex.openModifier(self.modKey, self.modGroup) or false
      end
      return false
    end
  end
  if item.kind == 'riftkey' and item.rewards then
    local label = g_ui.createWidget('CraftModLabel', bench.modList)
    label:setText(tr('Rewards: %s', item.rewards))
    label:setColor(GOOD)
  end
  showSockets(item)
end

-- ---------------------------------------------------------------- gear grid
local function buildGear()
  bench.gearList:destroyChildren()
  local items = rows(state and state.items)
  local current = state and state.item
  for _, it in ipairs(items) do
    local slot = g_ui.createWidget('CraftGearSlot', bench.gearList)
    slot:setItemId(tonumber(it.clientId) or 0)
    local rarity = tonumber(it.rarity) or 0
    local tip = it.name or ''
    if it.unique then
      tip = tip .. '\n' .. tr('Unique')
    elseif it.key then
      tip = tip .. '\n' .. tr('Rift Key')
    elseif rarity > 0 then
      tip = tip .. '\n' .. (it.rarityName or tr('Rarity %d', rarity))
    end
    if rarity > 0 or it.unique or it.key then
      slot:setBorderWidth(1)
      slot:setBorderColor(it.unique and '#e07b24' or it.key and KEY_COLOR or rarityColor(rarity))
    end
    if it.locked then
      tip = tip .. '\n' .. tr('Locked')
      slot:setOpacity(0.55)
    end
    if batchPaths and batchPaths[it.path] then
      slot:setBorderWidth(2)
      slot:setBorderColor('#a8321f') -- "salvage all" takes it
      tip = tip .. '\n' .. tr('In the salvage batch')
    end
    setTip(slot, tip)
    if current and current.path == it.path then
      slot:setBorderWidth(1)
      local kit = rawget(_G, 'ChaosKit')
      slot:setBorderColor(kit and kit.color('text.primary', '#f0e4d0') or '#f0e4d0') -- the item on the bench
      slot:setBackgroundColor(kit and kit.color('surface.active', '#332b23') or '#332b23')
    end
    local path, id = it.path, it.id
    slot.onMouseRelease = function(self, mousePos, button)
      if button == MouseLeftButton and self:containsPoint(mousePos) then
        setResult('')
        send('select', { path = path, id = id })
        return true
      end
      return false
    end
    slot.onDragEnter = function() return false end -- the grid is a picker, not a container
  end
  bench.gearEmpty:setVisible(#items == 0)
end

-- ---------------------------------------------------------------- history
local function buildHistory()
  bench.historyList:destroyChildren()
  local historyRows = rows(state and state.history)
  if #historyRows == 0 then
    local label = g_ui.createWidget('CraftHistoryLabel', bench.historyList)
    label:setText(tr('Nothing crafted yet.'))
    label:setColor(MUTED)
    return
  end
  for _, h in ipairs(historyRows) do
    local label = g_ui.createWidget('CraftHistoryLabel', bench.historyList)
    local when = tonumber(h.time) and os.date('%d.%m %H:%M', tonumber(h.time)) or ''
    label:setText(string.format('%s  %s: %s', when, h.orb or '?', h.text or ''))
    setTip(label, string.format('%s\n%s: %s', h.item or '', h.orb or '?', h.text or ''))
  end
end

-- ---------------------------------------------------------------- salvage tab
local SKIP_TEXT = { locked = 'locked', unique = 'unique', gems = 'with gems', above = 'above the rarity',
  cap = 'over the limit of %d', notBackpack = 'not in the backpack' }

local function shardWord(sv, n)
  if tonumber(n) == 1 then return sv.shardSingular or 'shard' end
  return sv.shardName or 'shards'
end

local function salvageView()
  return state and type(state.salvage) == 'table' and state.salvage or nil
end

local function fillCombos(sv)
  local batch = type(sv.batch) == 'table' and sv.batch or {}
  updatingUi = true
  local bags = list(sv.bags)
  local bagCombo = bench.salvagePanel.batchBox.bagCombo
  bagCombo:clearOptions()
  local current = 1
  for i, b in ipairs(bags) do
    local name = b.path == '' and tr('Main backpack') or b.name
    bagCombo:addOption(name or '?', b.path or '')
    if (b.path or '') == (batch.bag or '') then current = i end
  end
  if #bags > 0 then bagCombo:setCurrentIndex(current) end
  local rarityCombo = bench.salvagePanel.batchBox.rarityCombo
  rarityCombo:clearOptions()
  local ids = #list(sv.rarityIds) > 0 and list(sv.rarityIds) or RARITY_ID_FALLBACK
  local r = tonumber(batch.maxRarity) or 1
  local at = 1
  for i, name in ipairs(list(sv.rarityNames)) do
    rarityCombo:addOption(tr(name), ids[i] or i)
    if (ids[i] or i) <= r then at = i end -- the highest rarity not above the chosen id (an old 6 .. 9 shows as Legendary)
  end
  if #list(sv.rarityNames) > 0 then rarityCombo:setCurrentIndex(at) end
  updatingUi = false
end

local function onScopeChange()
  if updatingUi or not bench then return end
  local box = bench.salvagePanel.batchBox
  local bag = box.bagCombo:getCurrentOption()
  local rarity = box.rarityCombo:getCurrentOption()
  send('salvageScope', { bag = bag and bag.data or '', maxRarity = rarity and tonumber(rarity.data) or 1 })
end

local function updateRecipes(sv)
  local panel = bench.salvagePanel.recipeList
  panel:destroyChildren()
  local R = CraftingRecipeView
  for _, r in ipairs(list(sv.recipes)) do
    local row = g_ui.createWidget('CraftRecipeRow', panel)
    local cost = tonumber(r.cost) or 0
    local have = R.have(r, sv)
    row.icon:setItemId(tonumber(r.clientId) or 0)
    -- the full name is in the tooltip; a name too long for the cell is shortened at a word
    local name = r.name or r.key
    row.name:setText(name)
    local width = tonumber(row.name:getWidth())
    if width and (tonumber(row.name:getTextSize().width) or 0) > width then
      fitText(row.name, (name:gsub('^Orb of ', '')))
    end
    -- a shard recipe (Ember / Crown Shards) names its shards in amber, a rune shard recipe in violet
    fitText(row.cost, R.costText(r, sv))
    row.cost:setColor(have >= cost and (R.isShardRecipe(r) and '#ec8233' or '#b48cff') or OFF)
    local back = R.recycleBack(r)
    setTip(row, R.tip(r, sv))
    row.make:setEnabled(R.enabled(r, sv))
    local key = r.key
    local owned = tonumber(r.count) or 0
    row.make.onClick = function()
      if g_keyboard and g_keyboard.isShiftPressed and g_keyboard.isShiftPressed() and back > 0 then
        if owned > 0 then
          row.make:setEnabled(false)
          send('recycle', { key = key, count = math.min(owned, 100) })
        end
        return
      end
      local ctrl = g_keyboard and g_keyboard.isCtrlPressed and g_keyboard.isCtrlPressed() or false
      local n = R.combineCount(have, cost, sv.maxCombine, ctrl)
      if n < 1 then return end
      row.make:setEnabled(false)
      send('combine', { key = key, count = n })
    end
  end
end

local function updateSalvage()
  local sv = salvageView()
  batchPaths = nil
  if not bench or not sv then return end
  local panel = bench.salvagePanel
  panel.shardRow.shardIcon:setItemId(tonumber(sv.shardClientId) or 0)
  panel.shardRow.shardCount:setText(tr('Rune shards: %s', short(sv.shards)))
  panel.shardRow.shardHint:setText(sv.installed == false and tr('Salvage is not installed on this server.')
    or tr('Salvage gear into shards, shards into orbs.'))
  -- the item on the bench
  local item = state.item
  local box = panel.itemBox
  if not item then
    box.itemText:setText(tr('Put an item on the bench, or salvage a whole bag below.'))
    box.itemText:setColor(MUTED)
    box.salvageButton:setEnabled(false)
  else
    local s = type(item.salvage) == 'table' and item.salvage or {}
    if s.ok then
      box.itemText:setText(tr('%s: %d %s, %s%% chance of an orb.', item.name or '?', tonumber(s.shards) or 0,
        shardWord(sv, s.shards), tostring(s.orbChance or 0)))
      box.itemText:setColor(GOOD)
    else
      box.itemText:setText(tr('%s: %s', item.name or '?', s.why or tr('cannot be salvaged.')))
      box.itemText:setColor(BAD)
    end
    box.salvageButton:setEnabled(s.ok == true)
  end
  -- salvage all
  fillCombos(sv)
  local batch = type(sv.batch) == 'table' and sv.batch or nil
  local bbox = panel.batchBox
  if batch then
    batchPaths = {}
    for _, p in ipairs(list(batch.paths)) do batchPaths[p] = true end
    local count = tonumber(batch.count) or 0
    local lines = {}
    if count > 0 then
      lines[#lines + 1] = tr('%d %s -> %d %s, %s%% orb chance in total.', count, count == 1 and tr('item') or tr('items'),
        tonumber(batch.shards) or 0, shardWord(sv, batch.shards), tostring(batch.orbs or 0))
    else
      lines[#lines + 1] = tr('Nothing to salvage there.')
    end
    local skipped = {}
    for key, n in pairs(type(batch.skipped) == 'table' and batch.skipped or {}) do
      local text = SKIP_TEXT[key] or key
      skipped[#skipped + 1] = string.format('%d %s', tonumber(n) or 0, text:format(tonumber(batch.cap) or 50))
    end
    table.sort(skipped)
    if #skipped > 0 then lines[#lines + 1] = tr('Skipped: %s.', table.concat(skipped, ', ')) end
    bbox.batchText:setText(table.concat(lines, '\n'))
    bbox.batchButton:setText(count > 1 and tr('Salvage %d items', count) or count == 1 and tr('Salvage 1 item')
      or tr('Salvage all'))
    bbox.batchButton:setEnabled(sv.installed ~= false and count > 0)
  else
    bbox.batchText:setText('')
    bbox.batchButton:setEnabled(false)
  end
  updateRecipes(sv)
end

function salvageItem()
  local item = state and state.item
  if not item then return end
  bench.salvagePanel.itemBox.salvageButton:setEnabled(false)
  send('salvage', { path = item.path, id = item.id, sig = item.sig })
end

function toggleLock()
  local item = state and state.item
  if not item then return end
  send('lock', { path = item.path, id = item.id, on = not item.locked })
end

function salvageAll()
  local sv = salvageView()
  local batch = sv and type(sv.batch) == 'table' and sv.batch or nil
  if not batch or (tonumber(batch.count) or 0) <= 0 then return end
  if confirmBox then confirmBox:destroy() confirmBox = nil end
  local request = { bag = batch.bag or '', maxRarity = batch.maxRarity, sig = batch.sig }
  local function yes()
    if confirmBox then confirmBox:destroy() confirmBox = nil end
    send('salvageBatch', request)
  end
  local function no()
    if confirmBox then confirmBox:destroy() confirmBox = nil end
  end
  local names, ids = list(sv.rarityNames), #list(sv.rarityIds) > 0 and list(sv.rarityIds) or RARITY_ID_FALLBACK
  local upTo = '?'
  for i, name in ipairs(names) do
    if (ids[i] or i) <= (tonumber(batch.maxRarity) or 1) then upTo = tr(name) end
  end
  local text = tr('Salvage %d item(s) (rarity up to %s) into %d %s?\nLocked items, uniques and items with gems are kept.\nThis cannot be undone.',
    tonumber(batch.count) or 0, upTo, tonumber(batch.shards) or 0,
    sv.shardName or 'shards')
  if displayGeneralBox then
    confirmBox = displayGeneralBox(tr('Salvage all'), text,
      { { text = tr('Salvage all'), callback = yes }, { text = tr('Cancel'), callback = no }, anchor = AnchorHorizontalCenter }, yes, no)
  else
    yes()
  end
end

-- ---------------------------------------------------------------- protocol
local function onState(data)
  if type(data.item) ~= 'table' then data.item = nil end -- the item on the bench, or none
  state = data
  showItem(data.item)
  updateSalvage()
  buildGear()
  buildHistory()
  -- the Salvage tab asked for the bench (CraftingForge.classicOnce): the answer opens it; else forge.lua opens the Forge
  if data.open and not (CraftingForge and CraftingForge.wanted()) then
    if not isCraftingOpen('salvage') then setResult('') end
    if CraftingForge then CraftingForge.classicOnce = false end
    openCrafting('salvage', true)
  end
end

-- the Guide page (craftguide.lua) reads these
gemGuide = nil
function guideOrbs() return info and type(info.orbs) == 'table' and info.orbs or {} end
function guideCounts() return state and type(state.counts) == 'table' and state.counts or {} end
function guideGems() return gemGuide end

local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if not ok or type(msg) ~= 'table' then
    g_logger.error('[crafting] invalid JSON: ' .. tostring(msg))
    return
  end
  local data = type(msg.data) == 'table' and msg.data or {}
  if CraftingForge and type(msg.action) == 'string' then
    local okF, errF = pcall(CraftingForge.onMessage, msg.action, data) -- the Forge page (forge.lua) reads the same messages
    if not okF then g_logger.warning('[crafting] forge: ' .. tostring(errF)) end
  end
  if msg.action == 'info' then
    info = data
    refreshGuide() -- craftguide.lua
  elseif msg.action == 'gemguide' then
    gemGuide = data
    refreshGuide()
  elseif msg.action == 'state' then
    onState(data)
  elseif msg.action == 'result' then
    setResult(data.text, data.ok)
  end
end

-- an item dragged from a container onto the bench slot
local function onSlotDrop(self, widget, mousePos)
  local item = widget and widget.currentDragThing
  if not item or not item.isItem or not item:isItem() then return false end
  local pos = item:getPosition()
  if not pos or pos.x ~= 65535 then
    setResult(tr('Only items from your backpack can go on the bench.'), false)
    return true
  end
  setResult('')
  send('select', { pos = { x = pos.x, y = pos.y, z = pos.z }, clientId = item:getId() })
  return true
end

-- ---------------------------------------------------------------- the Crafting window (UI revamp batch 7, audit H11)
local PAGES = { 'forge', 'salvage', 'cube', 'rarity', 'guide' }
local HOW = { forge = 'crafting', salvage = 'salvage' } -- the "?" card of a page (game_howitworks)
local OWN = { forge = true, salvage = true, guide = true } -- pages this module draws; the cube is game_craftcube's, the rarity page game_rarityforge's (O931)
local pageHooks = {}
local pageWidgets, tabWidgets = {}, {}
local pageVisible = { rarity = false } -- Rarity Forge stays hidden until the server sends hello (beta S2)
local currentPage = 'forge'

local function validPage(key)
  for _, p in ipairs(PAGES) do if p == key then return key end end
  return nil
end

local function runHooks(key, name)
  for _, h in ipairs(pageHooks[key] or {}) do
    if type(h[name]) == 'function' then
      local ok, err = pcall(h[name])
      if not ok then g_logger.warning('[crafting] page ' .. key .. ' ' .. name .. ': ' .. tostring(err)) end
    end
  end
end

-- the widget a module fills: the page of `key`
function craftPage(key)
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

-- the window is open (on the page `key` when given)
function isCraftingOpen(key)
  if not window or not window:isVisible() then return false end
  return key == nil or currentPage == key
end

function getCraftingPage()
  return currentPage
end

-- a page another module fills stays greyed out while that module is missing, or hidden while the server keeps it off
local function pageReady(key)
  if pageVisible[key] == false then return false end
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
      local shown = pageVisible[p] ~= false
      tab:setVisible(shown)
      tab:setChecked(p == key)
      tab:setEnabled(shown and pageReady(p))
    end
  end
  local how = modules.game_howitworks
  if how then
    if HOW[key] then pcall(how.attach, window, HOW[key]) else pcall(how.detach, window) end
  end
end

function setPageVisible(key, visible)
  if not validPage(key) then return end
  local shown = visible ~= false
  pageVisible[key] = shown
  local tab = tabWidgets[key]
  if tab then
    tab:setVisible(shown)
    tab:setEnabled(shown and pageReady(key))
  end
  if not shown and pageWidgets[key] then pageWidgets[key]:setVisible(false) end
  if not shown and currentPage == key then
    if window and window:isVisible() then
      selectPage('forge')
    else
      currentPage = 'forge'
    end
  end
end

-- quiet: no onShow (the answer of a request opens the page, so it asks nothing again)
function openCrafting(key, quiet)
  if not window then return end
  key = validPage(key) or 'forge'
  if not pageReady(key) then key = 'forge' end
  selectPage(key)
  window:show()
  window:raise()
  window:focus()
  if not quiet then runHooks(key, 'onShow') end
end

function hideCrafting()
  if window and window:isVisible() then
    runHooks(currentPage, 'onHide')
    window:hide()
  end
end

-- Enter in the window: forge on the Forge page
function craftEnter()
  if isCraftingOpen('forge') and CraftingForge and CraftingForge.forge then CraftingForge.forge() end
end

function show()
  openCrafting('forge')
end

function hide()
  hideCrafting()
end

-- the menu's Crafting Bench entry: the Forge tab (the server's answer fills it)
function toggle()
  if not window then return end
  if isCraftingOpen('forge') then
    hideCrafting()
    return
  end
  openCrafting('forge')
end

-- the menu's Salvage entry: the Salvage tab
function openSalvage()
  if not window then return end
  if isCraftingOpen('salvage') then
    hideCrafting()
    return
  end
  openCrafting('salvage')
end

-- the game's item right-click menu: Lock item / Unlock item (lockmenu.lua; server salvage.lua action lockAt)
local ATTR = { RARITY = 1, LOCKED = 3, UNIQUE = 4 } -- ChaosItemAttr (game_itemrarity)
local function itemFlag(thing, key)
  local ok, v = pcall(function() return thing:getCustomAttribute(key) end)
  return ok and (tonumber(v) or 0) or 0
end

-- a piece of equipment: it has a cloth slot (armour, jewellery, shields) or is a weapon; false when the client cannot say
local function itemEquip(thing)
  local ok, slot = pcall(function() return thing:getClothSlot() end)
  if ok and (tonumber(slot) or 0) > 0 then return true end
  local okW, weapon = pcall(function() return thing:getType():isWeapon() end)
  return okW and weapon == true
end

local function menuInfo(lookThing, useThing)
  local thing = useThing or lookThing
  if not thing or not thing.isItem or not thing:isItem() then return nil end
  local A = rawget(_G, 'ChaosItemAttr') or ATTR
  local pos = thing:getPosition()
  local okName, name = pcall(function() return thing:getName() end)
  return { thing = thing, pos = pos and { x = pos.x, y = pos.y, z = pos.z } or nil,
    stackable = thing.isStackable and thing:isStackable() or false,
    container = thing.isContainer and thing:isContainer() or false,
    rarity = itemFlag(thing, A.RARITY), unique = itemFlag(thing, A.UNIQUE) > 0,
    locked = itemFlag(thing, A.LOCKED) > 0, name = okName and name or nil, equip = itemEquip(thing) }
end

local function hookMenu()
  local gi = modules.game_interface
  if not gi or not gi.addMenuHook then return end
  local K = CraftingLockMenu
  local function entry(id, label, wantLocked)
    gi.addMenuHook(id, label,
      function(_, lookThing, useThing)
        local ok, err = pcall(function()
          local i = menuInfo(lookThing, useThing)
          local req = i and K.request(i, i.thing:getId(), not wantLocked)
          if req then send('lockAt', req) end
        end)
        if not ok then g_logger.warning('[crafting] lock menu: ' .. tostring(err)) end
      end,
      function(_, lookThing, useThing)
        local ok, res = pcall(function() return K.show(menuInfo(lookThing, useThing), wantLocked) end)
        return ok and res or false
      end)
  end
  -- Forge (O719): the forge window opens with this item on the bench (forge.lua F.openWith)
  gi.addMenuHook('chaosItemForge', tr('Forge item'),
    function(_, lookThing, useThing)
      local ok, err = pcall(function()
        local i = menuInfo(lookThing, useThing)
        local req = i and K.forgeRequest(i, i.thing:getId())
        if req and CraftingForge and CraftingForge.openWith then CraftingForge.openWith(req) end
      end)
      if not ok then g_logger.warning('[crafting] forge menu: ' .. tostring(err)) end
    end,
    function(_, lookThing, useThing)
      local ok, res = pcall(function() return K.forgeShow(menuInfo(lookThing, useThing)) end)
      return ok and res or false
    end)
  entry('chaosItemLock', tr('Lock item'), false)
  entry('chaosItemUnlock', tr('Unlock item'), true)
end

local function onGameStart()
  hookMenu()
end

local function onGameEnd()
  hide()
  hideGuide() -- craftguide.lua
  state = nil
  if confirmBox then confirmBox:destroy() confirmBox = nil end
  if bench then setResult('') end
end

function init()
  window = g_ui.displayUI('crafting')
  window:hide()
  for _, p in ipairs(PAGES) do
    pageWidgets[p] = window:recursiveGetChildById(p .. 'Page')
    tabWidgets[p] = window:recursiveGetChildById(p .. 'Tab')
    if pageVisible[p] == false and tabWidgets[p] then tabWidgets[p]:setVisible(false) end
  end
  bench = pageWidgets.salvage
  -- the Salvage tab asks for the bench in its Salvage mode; the answer (a state with open) shows the page
  registerPage('salvage', { onShow = function()
    if CraftingForge then CraftingForge.classicOnce = true end
    send('salvageScope', { mode = 'salvage' }) -- the answer (a state) brings the "salvage all" preview
    send('open')
  end })
  bench.itemSlot.onDrop = onSlotDrop
  bench.itemSlot.onMouseRelease = function(self, mousePos, button)
    if button == MouseRightButton and state and state.item then
      send('clear')
      return true
    end
    return false
  end
  bench.salvagePanel.batchBox.bagCombo.onOptionChange = onScopeChange
  bench.salvagePanel.batchBox.rarityCombo.onOptionChange = onScopeChange
  -- wrapped texts: the boxes around them grow with them
  local sp = bench.salvagePanel
  followHeight(sp.shardRow, sp.shardRow.shardHint, 4, 36)
  followHeight(sp.itemBox, sp.itemBox.itemText, 6, 50)
  followHeight(sp.batchBox, sp.batchBox.batchButton, 6, 60)
  -- the item header: the separator goes below the slot or the header, whichever ends lower
  local function placeSeparator()
    local slot, last = bench.itemSlot, bench.itemSlots
    local bottom = math.max(slot:getY() + slot:getHeight(), last:getY() + last:getHeight())
    local margin = bottom - bench.itemPanel:getY() + 6
    if margin ~= bench.itemSep:getMarginTop() then bench.itemSep:setMarginTop(margin) end
  end
  connect(bench.itemSlots, { onGeometryChange = placeSeparator })
  -- the left column by the page height (CraftingForgeView.salvageColumn): Recent crafts keeps its room on a low window
  local function fitColumn()
    if not bench or not CraftingForgeView or not CraftingForgeView.salvageColumn then return end
    local item, gear = CraftingForgeView.salvageColumn(bench:getHeight(), bench.resultLabel:getHeight())
    if bench.itemPanel:getHeight() ~= item then bench.itemPanel:setHeight(item) end
    if bench.gearFrame:getHeight() ~= gear then bench.gearFrame:setHeight(gear) end
  end
  connect(bench, { onGeometryChange = fitColumn })
  connect(bench.resultLabel, { onGeometryChange = function(self)
    if self:getWidth() ~= self.fitWidth then fitResult() end
    fitColumn()
  end })
  if CraftingForge and CraftingForge.init then CraftingForge.init() end -- the Forge page (forge.lua)
  initGuide() -- the Guide page (craftguide.lua)
  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  if CraftingForge and CraftingForge.terminate then CraftingForge.terminate() end
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  destroyGuide() -- craftguide.lua
  if window then
    window:destroy()
    window = nil
  end
  bench = nil
  pageHooks, pageWidgets, tabWidgets = {}, {}, {}
  if confirmBox then confirmBox:destroy() confirmBox = nil end
  state = nil
end
