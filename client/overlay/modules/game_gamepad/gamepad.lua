-- The game controller (O1118, client/MANIFEST.md): the left stick walks (eight ways, through the client's own walking, so
-- queueing, turn delay and Smart Walk stay as with the keys), the right stick picks the monster it points at, the buttons press
-- the slots of the hotbar and the actions of gamepad_core.lua; LT held gives every button a second one. The state comes from
-- g_client.gamepadState (client base patch 0271); without it, without a controller or with the window in the background the
-- module does nothing. A slot is pressed through game_actionbar.onExecuteAction, exactly as its key: the same cooldowns and the
-- same repeat while it is held. Walking and slots rest while a text field or a window has the keys, as the keys do.
-- Settings: the Controller page of Settings, kept in the g_settings node chaos_gamepad.
local C = GamepadCore
local settings
local tickEvent
local running, held, walkDir, aimed = {}, nil, nil, false
local connected = false
local page, hooks, syncing

local function alive(w) return w and not w:isDestroyed() end
local function call(module, name, ...)
  local m = modules[module]
  if m and type(m[name]) == 'function' then
    local ok, res = pcall(m[name], ...)
    if ok then return res end
    g_logger.warning('[gamepad] ' .. module .. '.' .. name .. ': ' .. tostring(res))
  end
  return nil
end

local function blocked()
  return call('game_walking', 'isBlockWalk') == true
end

-- ---------------------------------------------------------------- walking
local function walkTo(dir)
  if dir == walkDir then
    if dir then call('game_walking', 'smartWalk', dir, 0) end
    return
  end
  if walkDir then call('game_walking', 'changeWalkDir', walkDir, true) end
  walkDir = dir
  if dir then
    call('game_walking', 'changeWalkDir', dir)
    call('game_walking', 'smartWalk', dir, 0)
  end
end

-- ---------------------------------------------------------------- targets
local function aim(x, y)
  local me = g_game.getLocalPlayer()
  local from = me and me:getPosition()
  local list = {}
  for _, c in ipairs(call('game_battle', 'getAttackableCreatures') or {}) do
    local p = c:isMonster() and c:getPosition()
    if from and p and p.z == from.z then list[#list + 1] = { dx = p.x - from.x, dy = p.y - from.y, creature = c } end
  end
  local guard = rawget(_G, 'ChaosTargetGuard')
  local best = C.pick(list, x, y)
  if not best or best.creature == g_game.getAttackingCreature() then return end
  if guard and guard.attackCycle and #guard.attackCycle({ best.creature }) == 0 then return end
  g_game.attack(best.creature)
  local helper = modules.game_helper
  if helper and helper.helperConfig then helper.helperConfig.currentLockedTargetId = best.creature:getId() end
end

local STEP = { [0] = { 0, -1 }, { 1, 0 }, { 0, 1 }, { -1, 0 }, { 1, -1 }, { 1, 1 }, { -1, 1 }, { -1, -1 } }

-- the NPC in front or beside, else the thing on the tile in front, else the one underfoot (a ladder, a corpse)
local function use()
  local me = g_game.getLocalPlayer()
  local at = me and me:getPosition()
  if not at then return end
  local best, bestDist
  for _, c in ipairs(g_map.getSpectators(at, false) or {}) do
    if c:isNpc() then
      local p = c:getPosition()
      local d = math.max(math.abs(p.x - at.x), math.abs(p.y - at.y))
      if p.z == at.z and d <= 3 and (not best or d < bestDist) then best, bestDist = c, d end
    end
  end
  if best then return call('game_interface', 'talkToNpc', best) end
  local s = STEP[me:getDirection()] or STEP[2]
  for _, p in ipairs({ { x = at.x + s[1], y = at.y + s[2], z = at.z }, at }) do
    local tile = g_map.getTile(p)
    local thing = tile and tile:getTopUseThing()
    if thing and thing:isItem() and (thing:isUsable() or thing:isContainer() or thing:isForceUse()) and not thing:isMultiUse() then
      return g_game.use(thing)
    end
  end
end

local function mark(kind)
  local target = g_game.getAttackingCreature()
  local me = g_game.getLocalPlayer()
  local pos = target and target:getPosition() or me and me:getPosition()
  if pos then call('game_mapmarkers', 'pingAt', pos, kind) end
end

-- ---------------------------------------------------------------- the buttons
local function slotOf(action)
  local hotbar = rawget(_G, 'ChaosHotbar')
  local n = tonumber(action:match('^slot(%d+)$'))
  if n or action == 'potion' or action == 'utility' then return true, hotbar and hotbar.slotButton and hotbar.slotButton(n or action) end
  return false
end

local function press(action)
  local isSlot, button = slotOf(action)
  if isSlot then
    if button and not blocked() then call('game_actionbar', 'onExecuteAction', button, false) end
  elseif action == 'next' then call('game_battle', 'chooseNextCreature')
  elseif action == 'prev' then call('game_battle', 'choosePrevCreature')
  elseif action == 'stop' then g_game.cancelAttackAndFollow()
  elseif action == 'use' then if not blocked() then use() end
  elseif action == 'go' or action == 'danger' or action == 'help' then mark(action)
  elseif action == 'close' then
    if not call('game_escclose', 'pressEscape') then
      local bar = modules.client_chaos_topbar
      local hub = bar and bar.ChaosTopBarHub
      if hub and hub.isOpen() then hub.close() elseif hub then hub.openFavourites() end
    end
  elseif action == 'map' then call('game_mapoverlay', 'toggle')
  elseif action == 'bag' then call('game_cinderspanels', 'toggle', 'I')
  end
end

local function hold(action)
  local isSlot, button = slotOf(action)
  if button and not blocked() then call('game_actionbar', 'onExecuteAction', button, true) end
end

local function release(action)
  local isSlot, button = slotOf(action)
  if button then call('game_actionbar', 'onCheckKeyUp', button) end
end

local function letGo()
  walkTo(nil)
  for _, action in pairs(running) do release(action) end
  running, held, aimed = {}, nil, false
end

local function showState()
  if alive(page) then page:recursiveGetChildById('padState'):setText(connected and tr('Controller connected.') or tr('No controller found. Plug it in: it is noticed within a few seconds.')) end
end

local function step()
  local raw = g_client.gamepadState()
  local there = type(raw) == 'table' and #raw == 7
  if there ~= connected then
    connected = there
    showState()
  end
  if not there or not settings.on or not g_game.isOnline() then
    letGo()
    return there
  end
  held = C.held(raw, held)
  local down, up = C.edges(running, held, settings)
  for _, action in ipairs(up) do release(action) end
  for _, action in ipairs(down) do press(action) end
  for _, action in pairs(running) do hold(action) end
  walkTo(not blocked() and C.direction(raw[2], raw[3], settings.zone, walkDir) or nil)
  local pointing = raw[4] * raw[4] + raw[5] * raw[5] >= 700 * 700
  if pointing and not aimed then aim(raw[4], raw[5]) end
  aimed = pointing or (aimed and raw[4] * raw[4] + raw[5] * raw[5] >= 400 * 400)
  return true
end

local function tick()
  local ok, there = pcall(step)
  if not ok then g_logger.warning('[gamepad] ' .. tostring(there)) end
  tickEvent = scheduleEvent(tick, ok and there and C.TICK_MS or C.LOOK_MS)
end

-- ---------------------------------------------------------------- the settings page
local function save() g_settings.setNode(C.NODE, settings) end

local function sync()
  if not alive(page) then return end
  syncing = true
  page:recursiveGetChildById('padOn'):setChecked(settings.on)
  page:recursiveGetChildById('padZone'):setValue(settings.zone)
  page:recursiveGetChildById('padZoneLabel'):setText(tr('Dead zone of the sticks: %d%%', settings.zone))
  for _, b in ipairs(C.BUTTONS) do
    local row = page:recursiveGetChildById('pad_' .. b.key)
    row.base:setCurrentIndex(C.KNOWN[settings.base[b.key]], true)
    row.lt:setCurrentIndex(C.KNOWN[settings.lt[b.key]], true)
  end
  syncing = false
  showState()
end

local function build()
  local host = modules.client_chaos_options
  local slot = host and host.settingsPage and host.settingsPage('gamepad')
  if not slot then return end
  page = g_ui.createWidget('GamepadPage', slot)
  page:recursiveGetChildById('padZone'):setRange(C.ZONE_MIN, C.ZONE_MAX)
  local list = page:recursiveGetChildById('padRows')
  for _, b in ipairs(C.BUTTONS) do
    local row = g_ui.createWidget('GamepadRow', list)
    row:setId('pad_' .. b.key)
    row.label:setText(tr(b.name))
    for _, layer in ipairs({ 'base', 'lt' }) do
      for _, a in ipairs(C.ACTIONS) do row[layer]:addOption(a.n and tr(a.name, a.n) or tr(a.name)) end
      row[layer].onOptionChange = function(box)
        if syncing then return end
        settings[layer][b.key] = C.ACTIONS[box.currentIndex or 1].key
        save()
      end
    end
  end
  page:recursiveGetChildById('padOn').onCheckChange = function(_, checked)
    if syncing then return end
    settings.on = checked == true
    save()
  end
  page:recursiveGetChildById('padZone').onValueChange = function(_, value)
    if syncing then return end
    settings.zone = value
    page:recursiveGetChildById('padZoneLabel'):setText(tr('Dead zone of the sticks: %d%%', value))
    save()
  end
  page:recursiveGetChildById('padReset').onClick = function()
    settings = C.sanitize({ on = settings.on })
    save()
    sync()
  end
  hooks = { onShow = sync }
  host.registerPage('gamepad', hooks)
  sync()
end

function isConnected() return connected end

function init()
  settings = C.sanitize(g_settings.getNode(C.NODE))
  if g_app.isMobile() then return end
  g_ui.importStyle('gamepad')
  build()
  if g_client and g_client.gamepadState then tick() end
end

function terminate()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  letGo()
  local host = modules.client_chaos_options
  if hooks and host and host.unregisterPage then pcall(host.unregisterPage, 'gamepad', hooks) end
  if alive(page) then page:destroy() end
  page, hooks = nil, nil
end
