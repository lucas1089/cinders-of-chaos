-- game_debufficons (client/MANIFEST.md "Debuff icons (O944)"): small icons of the debuffs a monster carries (burn, freeze,
-- shock, poison, bleed, curse, slow, soak, daze, stun, confusion, and the new spells' weaken, sunder, expose, taunt) in a row under its health bar on the map, and under the
-- bar of the monster you attack (game_monsterbar, its `debuffs` row). Your own debuffs are bright, another player's dim;
-- a 1 px line under an icon shrinks with the time left (none when the server knows no end), a number of stacks shows in
-- the tooltip of the monster bar row. At most 6 a monster (DebuffIconsLogic.MAX).
-- The server (debuff_icons.lua, extended opcode 185) tells which monsters near the player carry what, only what changed;
-- the module draws on those messages only. One timer of DebuffIconsLogic.TICK_MS runs while a shown debuff has a known
-- end: it moves the time lines (widths only, no new widget) and drops the ended icons.
-- The map row is a creature top widget (as game_statusfx's canvas) of L.MAX icon widgets made once per monster and reused.
-- Option: Options > Graphics "Debuff icons under monster bars" (debuffIcons, default on, base patch 0246 -> onOption);
-- off, the module tells the server to stop sending. Pure rules: debufficons_logic.lua.
local L = DebuffIconsLogic
local model = L.newModel()
local enabled = false
local live = false           -- the server said cfg on
local hosts = {}             -- creature id -> {creature, widget, icons = {L.MAX {icon, line}}}
local bar = nil              -- the monster bar's row: {box, icons}
local targetId = nil
local tickEvent = nil
local reported = false

local function warn(what, err)
  if reported then return end
  reported = true
  g_logger.warning('[debufficons] ' .. what .. ': ' .. tostring(err))
end

local function safe(what, fn)
  return function(...)
    local ok, err = pcall(fn, ...)
    if not ok then warn(what, err) end
  end
end

local function now() return g_clock.millis() end
local function alive(w) return w ~= nil and not w:isDestroyed() end

local function spriteSize()
  local ok, s = pcall(function() return g_sprites.spriteSize() end)
  return ok and tonumber(s) or 32
end

-- ---------------------------------------------------------------- one icon
local function makeIcon(parent, style)
  local icon = g_ui.createWidget(style, parent)
  icon:setImageSource(L.IMAGE)
  local line = icon:getChildById('line')
  icon:setVisible(false)
  return { icon = icon, line = line, kind = nil }
end

local function paintIcon(slot, row, t, size)
  local icon = slot.icon
  if slot.kind ~= row.kind then
    slot.kind = row.kind
    icon:setImageClip(L.clip(row.kind))
    icon:setImageColor(L.TINTS[row.kind])
  end
  if slot.own ~= row.own then
    slot.own = row.own
    icon:setOpacity(L.opacity(row))
  end
  if slot.line then
    local w = L.timeWidth(row, t, size)
    if slot.lineW ~= w then
      slot.lineW = w
      slot.line:setVisible(w > 0 and row.endAt > 0)
      if w > 0 then slot.line:setWidth(w) end
    end
  end
  if not icon:isVisible() then icon:setVisible(true) end
end

local function hideFrom(icons, from)
  for i = from, #icons do
    local s = icons[i]
    if s.icon:isVisible() then s.icon:setVisible(false) end
  end
end

-- the row's icons for `list`, centred in a box `width` px wide
local function paintRow(icons, list, t, size, width)
  local n = math.min(#list, #icons)
  for i = 1, n do
    local s = icons[i]
    local x = L.slotX(i, n, size, width)
    if s.x ~= x then
      s.x = x
      s.icon:setMarginLeft(x)
    end
    paintIcon(s, list[i], t, size)
  end
  hideFrom(icons, n + 1)
end

-- ---------------------------------------------------------------- the row on a creature
-- take the row off its creature (option off, end of the game): when it is the creature's only top widget they are all
-- cleared, else it is only hidden (the engine's remove of one creature widget is unsafe) and goes with the creature
local function release(h)
  local w, c = h.widget, h.creature
  if not alive(w) then return end
  local cleared = false
  if c and not c:isRemoved() then
    local ok, list = pcall(function() return c:getTopWidgets() end)
    if ok and type(list) == 'table' and #list == 1 and list[1] == w then
      cleared = pcall(function() c:clearTopWidgets() end)
    end
  end
  if not cleared then
    hideFrom(h.icons, 1)
    w:setOpacity(0)
  end
end

local function drop(id)
  local h = hosts[id]
  hosts[id] = nil
  if h then release(h) end
end

-- forget the rows of creatures that left the map (their widgets went with them)
local function pruneHosts()
  for id, h in pairs(hosts) do
    local c = g_map.getCreatureById(id)
    if not c or c ~= h.creature or c:isRemoved() or not alive(h.widget) then hosts[id] = nil end
  end
end

local function host(creature, id)
  local h = hosts[id]
  if h and h.creature == creature and alive(h.widget) then return h end
  hosts[id] = nil
  if not creature.addTopWidget then return nil end
  local spr = spriteSize()
  local okSize, px = pcall(function() return creature:getExactSize() end)
  local tiles = 1
  if okSize and tonumber(px) and px > 0 then tiles = math.max(1, math.min(3, math.ceil(px / spr - 0.51))) end
  local okLift, lift = pcall(function() return creature:getInformationLift() end)
  local width = L.rowWidth(L.CELL)
  local ml, mt = L.rowMargins(spr, tiles, okLift and tonumber(lift) or 0, width)
  local w = g_ui.createWidget('DebuffIconRow')
  w:resize(width, L.ROW_H)
  pcall(function() w:setMarginLeft(ml) end)
  pcall(function() w:setMarginTop(mt) end)
  creature:addTopWidget(w)
  h = { creature = creature, widget = w, side = 'Top', icons = {}, width = width }
  for i = 1, L.MAX do h.icons[i] = makeIcon(w, 'DebuffIcon') end
  hosts[id] = h
  return h
end

-- ---------------------------------------------------------------- the monster bar row
local function barRow()
  if bar and alive(bar.box) then return bar end
  bar = nil
  local mb = rootWidget and rootWidget:recursiveGetChildById('monsterBar')
  local box = mb and mb:getChildById('debuffs')
  if not box then return nil end
  bar = { box = box, icons = {} }
  for i = 1, L.MAX do bar.icons[i] = makeIcon(box, 'DebuffIconBar') end
  return bar
end

local function paintBar(t)
  local b = barRow()
  if not b then return end
  local list = enabled and targetId and model.lists[targetId] or nil
  if not list or #list == 0 then
    hideFrom(b.icons, 1)
    return
  end
  local size = b.icons[1].icon:getWidth()
  paintRow(b.icons, list, t, size, b.box:getWidth())
  for i = 1, math.min(#list, #b.icons) do
    local row = list[i]
    local secs = L.seconds(row, t)
    local key = row.kind .. ':' .. tostring(row.stacks) .. ':' .. tostring(secs)
    local s = b.icons[i]
    if s.tip ~= key then
      s.tip = key
      local text = tr(L.NAMES[row.kind])
      if row.stacks > 1 then text = text .. ' x' .. row.stacks end
      if secs then text = text .. ' (' .. secs .. 's)' end
      s.icon:setTooltip(text)
    end
  end
end

-- ---------------------------------------------------------------- drawing
local stopTick

-- a monster without debuffs keeps its row hidden, so the next debuff reuses it
local function render(id, t)
  local list = model.lists[id]
  if not list then
    local h = hosts[id]
    if h then hideFrom(h.icons, 1) end
  else
    local c = g_map.getCreatureById(id)
    if not c or c:isRemoved() then
      model.lists[id] = nil
      hosts[id] = nil
    else
      local h = host(c, id)
      if h then paintRow(h.icons, list, t, L.CELL, h.width) end
    end
  end
  if id == targetId then paintBar(t) end
end

local function tick()
  local t = now()
  local ids = {}
  for id in pairs(model.lists) do ids[#ids + 1] = id end
  for _, id in ipairs(ids) do
    L.expire(model, id, t)
    render(id, t)
  end
  if not L.anyTimed(model) then stopTick() end
end

stopTick = function()
  if tickEvent then removeEvent(tickEvent) end
  tickEvent = nil
end

local function startTick()
  if not tickEvent and L.anyTimed(model) then tickEvent = cycleEvent(safe('tick', tick), L.TICK_MS) end
end

local function clearAll()
  stopTick()
  for id in pairs(hosts) do drop(id) end
  hosts = {}
  model = L.newModel()
  if bar and alive(bar.box) then hideFrom(bar.icons, 1) end
end

-- ---------------------------------------------------------------- the server
local function sendHello(on)
  local protocol = g_game.getProtocolGame()
  if protocol then protocol:sendExtendedOpcode(L.OPCODE, json.encode(L.hello(on))) end
end

local function onOpcode(protocol, opcode, msg)
  local c = L.parseCfg(msg)
  if c then
    live = c.on
    if not live then clearAll() end
    return
  end
  local list = L.parseList(msg)
  if not list or not enabled then return end
  local t = now()
  pruneHosts()
  for _, item in ipairs(list) do
    L.set(model, item.id, item.rows, t)
    render(item.id, t)
  end
  startTick()
end

local function onTarget(creature)
  targetId = creature and creature:isMonster() and creature:getId() or nil
  paintBar(now())
end

-- ---------------------------------------------------------------- option
local function optionValue()
  local cs = modules.client_settings
  local ok, v = pcall(function() return cs and cs.getOption and cs.getOption(L.OPTION) end)
  if ok and v ~= nil then return L.optionOn(v) end
  local ok2, has = pcall(g_settings.exists, L.OPTION)
  if ok2 and has then
    local ok3, b = pcall(g_settings.getBoolean, L.OPTION)
    if ok3 then return L.optionOn(b) end
  end
  return true
end

local function start()
  if enabled or not g_game.isOnline() then return end
  enabled = true
  sendHello(true)
end

local function stop()
  if not enabled then return end
  enabled = false
  clearAll()
  if g_game.isOnline() then pcall(sendHello, false) end
end

-- from the options' apply (client_settings dataset.lua, base patch 0246)
function onOption(name, value)
  if name ~= L.OPTION then return end
  if L.optionOn(value) then start() else stop() end
end

local function onGameStart()
  enabled = false
  live = false
  clearAll()
  targetId = nil
  if optionValue() then start() end
end

local function onGameEnd()
  enabled = false
  live = false
  targetId = nil
  clearAll()
end

local handlers = {}

function init()
  g_ui.importStyle('debufficons')
  handlers.opcode = safe('opcode', onOpcode)
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd),
    onAttackingCreatureChange = safe('target', onTarget) }
  ProtocolGame.registerExtendedJSONOpcode(L.OPCODE, handlers.opcode)
  connect(g_game, handlers.game)
  if g_game.isOnline() then handlers.game.onGameStart() end
end

function terminate()
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, L.OPCODE)
  if enabled and g_game.isOnline() then pcall(sendHello, false) end
  enabled = false
  clearAll()
  if bar and alive(bar.box) then bar.box:destroyChildren() end
  bar = nil
end
