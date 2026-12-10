-- Recipe Cube (O870, server craftcube.lua): essences, socket runes and the recipes of the deterministic crafting layer.
-- Since UI revamp batch 7 (audit H11) a page of the Crafting window: CraftCubePanel goes into game_crafting's cubePage
-- (craftPage('cube')), the page's tab asks the server for the state (registerPage onShow). Opened from the menu,
-- Trade > Craft > Recipe Cube (ChaosTopBar.addEntry), or the window's Recipe Cube tab. The server talks on extended opcode
-- 183 (JSON, joined by registerExtendedJSONOpcode):
--   client -> server  open | preview {slots = [{path, id}], recipe, element} | combine {the same}
--   server -> client  info {recipes, tiers, families, runes, runeCost, minLevel}, state {items, capped},
--                     preview {ok, recipe, gold, why, text}, result {ok, recipe, text}
-- The server checks everything again; the window only picks. Pure parts: craftcubeview.lua (craftcubeview_test.lua).

local OPCODE = 183

local window             -- the page's panel (CraftCubePanel), inside the Crafting window
local info, state
local recipes = {}
local recipeKey = 'imbue'
local element
local slots = {}
local handlers = {}
local updating = false
local ready = nil        -- the server's preview of the slots as they are now (nil until it answers): Combine's light

local V = CraftCubeView

local function alive(w)
  if not w then return false end
  local ok, destroyed = pcall(function() return w:isDestroyed() end)
  return ok and not destroyed
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then g_logger.warning('[craftcube] ' .. what .. ': ' .. tostring(err)) end
  end
end

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol and g_game.isOnline() then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

-- a view text {pattern, args...} through tr(); '%s' alone passes a value (an item name, a server text) as it is
local function text(t)
  if type(t) ~= 'table' then return '' end
  if t[1] == '%s' then return tostring(t[2] or '') end
  if t[1] == '%dx %s' then return string.format('%dx %s', t[2] or 0, tostring(t[3] or '')) end
  local args = {}
  for i = 2, #t do
    local a = t[i]
    if type(a) == 'string' and a:find('%a%a') then a = tr(a) end
    args[#args + 1] = a
  end
  return tr(t[1], (table.unpack or unpack)(args))
end

local function slotMax()
  local r = V.recipeOf(recipes, recipeKey)
  return r and r.slots or 3
end

-- Combine is lit only over items the server's preview called ready (CraftCubeView.canCombine)
local function updateCombine()
  if not alive(window) or not window.combineButton then return end
  window.combineButton:setEnabled(V.canCombine(slots, ready))
end

local function askPreview()
  ready = nil
  updateCombine()
  if #slots == 0 then return end
  send('preview', V.payload(slots, recipeKey, element))
end

local function renderSlots()
  if not alive(window) then return end
  local names = {}
  for i = 1, 3 do
    local w = window['slot' .. i]
    local s = slots[i]
    w:setVisible(i <= slotMax())
    if s then
      w:setItemId(tonumber(s.cid) or 0)
      w:setItemCount(math.max(1, tonumber(s.count) or 1))
      names[#names + 1] = text(V.itemLine(s))
    else
      w:setItemId(0)
    end
  end
  window.slotNames:setText(table.concat(names, '\n'))
  ready = nil -- the slots changed: the last preview no longer speaks for them
  updateCombine()
  if #slots == 0 then
    local line, color = V.preview(nil)
    window.preview:setText(text(line))
    window.preview:setColor(color)
  end
end

local function renderList()
  if not alive(window) then return end
  window.itemList:destroyChildren()
  local list = V.items(state, recipeKey)
  for _, it in ipairs(list) do
    local row = g_ui.createWidget('CraftCubeRow', window.itemList)
    row.icon:setItemId(tonumber(it.cid) or 0)
    row.icon:setItemCount(math.max(1, tonumber(it.count) or 1))
    row.name:setText(text(V.itemLine(it)))
    row.onClick = function()
      local _, added = V.add(slots, it, slotMax())
      if added then
        renderSlots()
        askPreview()
      end
    end
  end
  if not state then
    window.listInfo:setText(tr('Loading...'))
  elseif #list == 0 then
    window.listInfo:setText(tr('Nothing in your backpack fits this recipe.'))
  else
    window.listInfo:setText('')
  end
end

local function renderRecipe()
  if not alive(window) then return end
  local r = V.recipeOf(recipes, recipeKey)
  window.what:setText(r and tr(r.what) or '')
  local hasElements = r and #r.elements > 0
  window.elementLabel:setVisible(hasElements and true or false)
  window.elementBox:setVisible(hasElements and true or false)
  if hasElements then
    updating = true
    window.elementBox:clearOptions()
    for _, e in ipairs(r.elements) do
      window.elementBox:addOption(tr(V.ELEMENTS[e]), e)
    end
    element = element or r.elements[1]
    pcall(function() window.elementBox:setCurrentOptionByData(element, true) end)
    updating = false
  else
    element = nil
  end
end

local function renderInfo()
  if not alive(window) then return end
  recipes = V.recipes(info)
  updating = true
  window.recipeBox:clearOptions()
  for _, r in ipairs(recipes) do
    window.recipeBox:addOption(tr(r.name), r.key)
  end
  if not V.recipeOf(recipes, recipeKey) and recipes[1] then recipeKey = recipes[1].key end
  pcall(function() window.recipeBox:setCurrentOptionByData(recipeKey, true) end)
  updating = false
  local lines = { tr('Essences') }
  for _, l in ipairs(V.tierLines(info)) do lines[#lines + 1] = text(l) end
  local cost = tonumber(type(info) == 'table' and info.runeCost) or 0
  if cost > 0 then
    lines[#lines + 1] = tr('Socket runes: use one with a free socket; taking it out costs %d gold.', cost)
  end
  window.tiers:setText(table.concat(lines, '\n'))
  renderRecipe()
end

function clear()
  slots = {}
  renderSlots()
end

function combine()
  if not V.canCombine(slots, ready) then return end
  send('combine', V.payload(slots, recipeKey, element))
end

local function host()
  return modules.game_crafting
end

local function isOpen()
  local h = host()
  return alive(window) and h ~= nil and h.isCraftingOpen ~= nil and h.isCraftingOpen('cube')
end

-- the Recipe Cube tab of the Crafting window; its onShow asks the server
function show()
  local h = host()
  if not alive(window) or not h then return end
  h.openCrafting('cube')
end

function hide()
  local h = host()
  if isOpen() then h.hideCrafting() end
end

function toggle()
  if not alive(window) then return end
  if isOpen() then
    hide()
  else
    show()
  end
end

local pageHooks = { onShow = function() send('open') end }

local function onMessage(protocol, opcode, msg)
  if type(msg) ~= 'table' or type(msg.data) ~= 'table' then return end
  local d = msg.data
  if msg.action == 'info' then
    info = d
    renderInfo()
  elseif msg.action == 'state' then
    state = d
    slots = V.prune(slots, state)
    renderList()
    renderSlots()
    askPreview()
  elseif msg.action == 'preview' or msg.action == 'result' then
    if alive(window) then
      local line, color = V.preview(d)
      if msg.action == 'preview' then
        ready = d
        updateCombine()
      end
      if msg.action == 'result' and d.ok then
        line, color = { '%s', d.text or '' }, V.OK
        slots = {}
        renderSlots()
      end
      window.preview:setText(text(line))
      window.preview:setColor(color)
    end
  end
end

local function onRecipeChange(combo, label, data)
  if updating or not data then return end
  recipeKey = data
  element = nil
  slots = {}
  renderRecipe()
  renderList()
  renderSlots()
end

local function onElementChange(combo, label, data)
  if updating or not data then return end
  element = data
  askPreview()
end

local function addMenu()
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if not api or not api.addEntry or handlers.menu then return end
  handlers.menu = pcall(api.addEntry, 'economy',
    { text = 'Recipe Cube', icon = 'proficiency', modules = { 'game_craftcube' }, fns = { 'toggle' } })
end

local function onGameStart()
  state, info = nil, nil
  slots = {}
  addMenu()
end

local function onGameEnd()
  state, info = nil, nil
  slots = {}
end

function init()
  local h = host()
  local page = h and h.craftPage and h.craftPage('cube')
  local ok, ui = false, 'no Crafting window (game_crafting)'
  if page then
    g_ui.importStyle('craftcube')
    ok, ui = pcall(g_ui.createWidget, 'CraftCubePanel', page)
  end
  if ok and ui then
    window = ui
    h.registerPage('cube', pageHooks)
    window.recipeBox.onOptionChange = safe('recipe', onRecipeChange)
    window.elementBox.onOptionChange = safe('element', onElementChange)
    for i = 1, 3 do
      local idx = i
      window['slot' .. i].onClick = function()
        V.remove(slots, idx)
        renderSlots()
        askPreview()
      end
    end
  else
    g_logger.warning('[craftcube] window not loaded: ' .. tostring(ui))
  end
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  connect(g_game, handlers.game)
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  if handlers.game then disconnect(g_game, handlers.game) end
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  local h = host()
  if h and h.unregisterPage then pcall(h.unregisterPage, 'cube', pageHooks) end
  if alive(window) then window:destroy() end
  window, state, info = nil, nil, nil
  handlers = {}
end
