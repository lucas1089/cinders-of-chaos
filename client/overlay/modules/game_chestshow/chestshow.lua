-- game_chestshow (O1032; client/MANIFEST.md "Chest presence (O1032)"): quest chests, event chests (the rift chest, the Sealed
-- Coffer) and the Cursed Chest stand out on the map while the viewer has not opened them, and open with a show.
--   light    ONE widget per chest over its tile (Tile:addOverlayWidget, base patch 0041; screen pixels, so it follows the zoom):
--            a strip of 64 x 128 frames of client/tools/gen_chestshow_art.py in the kind's colour; the nearest RICH_CAP animate on
--            one timer, the rest up to MAX_DRAW hold a frame. The floor aura of game_chestaura stays under the chest (the smoke of the
--            pair 122 looks, the Cursed Chest's smoke, the old reward chest's sigil), is muted under an event chest of an old look
--            (it wears this module's smoke only) and under an opened one (chestshow_logic.lua L.muteAura).
--   name     a label with the kit's tooltip plate over the nearest LABEL_CAP chests, in the kind's colour
--   opening  the burst strip on the chest (12 frames of 60 ms), the chest sound (game_chaossound 'chest'), the items flying to the
--            player (game_lootburst.onExplode) and a reveal card in the kit's style with the items in their rarity colours
-- Messages: the server's chestshow.lua on opcode 118, handed here by game_chestaura (onServer). Rules: chestshow_logic.lua
-- (chestshow_test.lua). Option: Options > Graphics "Lights over quest and event chests" (chestShow, default on, base patch 0257
-- -> onOption). Not run in a client.

local L = ChestShowLogic

local enabled = false
local chests = {}      -- key -> {pos, kind, opened}: the server's last list
local lights = {}      -- key -> {w, label, tile, kind, rich, frame, fit, burstAt, burstKind}
local animEvent, maintainEvent
local reveal, revealEvent
local reported = {}
local mutedKeys = {}   -- keys whose game_chestaura floor aura this module muted

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[chestshow] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function now() return g_clock.millis() end
local function alive(w) return w ~= nil and not w:isDestroyed() end

-- the chest's name in the player's language
local function kindName(kind)
  if kind == 'quest' then return tr('Quest Chest') end
  if kind == 'event' then return tr('Event Chest') end
  return tr('Cursed Chest')
end

local function hasWidgets()
  return type(Tile) == 'table' and Tile.addOverlayWidget ~= nil and Tile.removeOverlayWidget ~= nil and Tile.hasOverlayWidget ~= nil
    and g_map ~= nil and g_map.getTile ~= nil
end

local function spriteSize()
  local ok, s = pcall(function() return g_sprites.spriteSize() end)
  s = ok and tonumber(s) or nil
  if not s or s <= 0 then return 32 end
  return s
end

local function tileSize()
  local gi = modules.game_interface
  local panel = gi and gi.getMapPanel and gi.getMapPanel()
  local vd = panel and panel:getVisibleDimension()
  local r = panel and panel:getRect()
  if not vd or not r or vd.width <= 0 or vd.height <= 0 then return 64, 64 end
  local w, h = r.width / vd.width, r.height / vd.height
  if panel:isKeepAspectRatioEnabled() then
    local m = math.min(w, h)
    return m, m
  end
  return w, h
end

local function localPos()
  local me = g_game.getLocalPlayer()
  return me and me:getPosition() or nil
end

-- a 2 x 2 chest look on the tile (the Sealed Coffer, the old cursed looks): game_chestaura's table knows them
local function isBig(pos)
  local A = rawget(_G, 'ChestAuraLogic') or (modules.game_chestaura and modules.game_chestaura.ChestAuraLogic)
  local tile = g_map.getTile(pos)
  if not A or not tile then return false end
  for _, item in ipairs(tile:getItems() or {}) do
    local def = A.CHESTS and A.CHESTS[item:getId()]
    if def and def.big then return true end
  end
  return false
end

-- the aura strip game_chestaura draws on a chest's tile, or nil
local function auraArt(pos)
  local A = rawget(_G, 'ChestAuraLogic') or (modules.game_chestaura and modules.game_chestaura.ChestAuraLogic)
  local tile = g_map.getTile(pos)
  if not A or not tile then return nil end
  for _, item in ipairs(tile:getItems() or {}) do
    local def = A.CHESTS and A.CHESTS[item:getId()]
    if def then return def.art end
  end
  return nil
end

local function aura(pos, on, key)
  local ca = modules.game_chestaura
  if ca and ca.setChestMuted then
    ca.setChestMuted(pos, on)
    mutedKeys[key] = on and pos or nil
  end
end

-- ---------------------------------------------------------------- widgets
local function fit(e)
  local tw, th = tileSize()
  local spr = spriteSize()
  local key = table.concat({ math.floor(tw + 0.5), math.floor(th + 0.5), spr, e.big and 1 or 0 }, ',')
  if e.fit == key then return end
  e.fit = key
  local width, height, ml, mt, sy = L.box(tw, th, spr, e.big)
  e.w:resize(width, height)
  e.w:setMarginLeft(ml)
  e.w:setMarginTop(mt)
  if alive(e.label) then e.label:setMarginTop(L.labelTop(sy)) end
end

local function attach(e)
  local tile = g_map.getTile(e.pos)
  if not tile then
    e.tile = nil
    return
  end
  if not tile:hasOverlayWidget(e.w) then tile:addOverlayWidget(e.w) end
  e.tile = tile
end

local function drop(key)
  local e = lights[key]
  if not e then return end
  lights[key] = nil
  if alive(e.w) then
    if e.tile then pcall(e.tile.removeOverlayWidget, e.tile, e.w) end
    e.w:destroy()
  end
end

local function setFrame(e, f)
  if e.frame == f then return end
  e.frame = f
  e.w:setImageClip(L.clip(f))
end

local function newLight(c)
  local w = g_ui.createWidget('ChestShowLight')
  w:setImageSource(L.idlePath(c.kind))
  local e = { w = w, pos = c.pos, kind = c.kind, rich = c.rich, big = isBig(c.pos) }
  e.frame = nil
  setFrame(e, L.idleFrame(now()))
  if c.label then
    e.label = g_ui.createWidget('ChestShowLabel', w)
    e.label:setText(kindName(c.kind))
    e.label:setColor(L.KINDS[c.kind].color)
  end
  fit(e)
  attach(e)
  return e
end

local function startAnim()
  if animEvent then return end
  animEvent = cycleEvent(safe('anim', function()
    if not g_game.isOnline() then return end
    local t = now()
    local any = false
    local idle = L.idleFrame(t)
    for key, e in pairs(lights) do
      if not alive(e.w) then
        lights[key] = nil
      elseif e.burstAt then
        any = true
        local f = L.burstFrame(t - e.burstAt)
        if f then
          setFrame(e, f)
        else
          drop(key) -- the burst is over; an opened chest has no light
        end
      elseif e.rich then
        any = true
        setFrame(e, idle)
      end
    end
    if not any then
      removeEvent(animEvent)
      animEvent = nil
    end
  end), L.ART.burstMs)
end

-- the lights follow the server's list, the player's floor and the cap
local function refresh()
  if not enabled or not hasWidgets() then return end
  local me = localPos()
  local want = {}
  for _, c in ipairs(L.pick(chests, me)) do want[c.key] = c end
  for key, e in pairs(lights) do
    if not e.burstAt and not want[key] then drop(key) end
  end
  for key, c in pairs(want) do
    local e = lights[key]
    if e and not e.burstAt and (e.rich ~= c.rich or (c.label and not alive(e.label)) or (not c.label and alive(e.label))) then
      drop(key)
      e = nil
    end
    if not e then lights[key] = newLight(c) end
  end
  -- game_chestaura's floor aura: the smoke stays under the chest (L.muteAura), muted under an event chest of an old look and
  -- under opened ones
  for key, c in pairs(chests) do
    local m = L.muteAura(c, auraArt(c.pos))
    if m and not mutedKeys[key] then aura(c.pos, true, key) elseif not m and mutedKeys[key] then aura(c.pos, false, key) end
  end
  for key, pos in pairs(mutedKeys) do
    if not chests[key] then aura(pos, false, key) end
  end
  startAnim()
end

local function maintain()
  if not enabled then return end
  for key, e in pairs(lights) do
    if not alive(e.w) then
      lights[key] = nil
    else
      fit(e)
      if not e.tile or not e.tile:hasOverlayWidget(e.w) then attach(e) end
    end
  end
  refresh()
end

-- ---------------------------------------------------------------- the opening
local function hideReveal()
  if revealEvent then
    removeEvent(revealEvent)
    revealEvent = nil
  end
  if alive(reveal) then reveal:destroy() end
  reveal = nil
end

local function showReveal(open)
  local v = L.reveal(open)
  if not v then return end
  hideReveal()
  local gi = modules.game_interface
  local root = gi and gi.getRootPanel and gi.getRootPanel() or rootWidget
  reveal = g_ui.createWidget('ChestShowReveal', root)
  if not reveal then return end
  local title = reveal:getChildById('title')
  title:setText(tr('%s opened!', kindName(open.kind)))
  title:setColor(v.color)
  local list = reveal:getChildById('rows')
  for _, r in ipairs(v.rows) do
    local row = g_ui.createWidget('ChestShowRow', list)
    local slot = row:getChildById('slot')
    if r.id > 0 then
      slot:setItemId(r.id)
      if r.count > 1 then slot:setItemCount(r.count) end
    end
    local rim = slot:getChildById('rarity')
    if rim then rim:setImageColor(r.color) end
    local name = row:getChildById('name')
    name:setText(r.count > 1 and (r.count .. 'x ' .. r.name) or r.name)
    name:setColor(r.color)
  end
  local gold = reveal:getChildById('gold')
  if v.gold > 0 then
    local loc = rawget(_G, 'ChaosLocale')
    local n = type(loc) == 'table' and type(loc.int) == 'function' and loc.int(v.gold) or tostring(v.gold)
    gold:setText(tr('%s gold', n))
  elseif #v.rows == 0 then
    gold:setText(tr('Your reward is in your backpack.'))
  else
    gold:hide()
  end
  local mobile = g_platform and g_platform.isMobile and g_platform.isMobile() or false
  reveal:setHeight(L.revealHeight(#v.rows, v.gold > 0 or #v.rows == 0, mobile))
  local close = reveal:getChildById('closeX')
  if close then close.onClick = hideReveal end
  revealEvent = scheduleEvent(safe('reveal', hideReveal), L.REVEAL_MS)
end

-- the elemental chest on a tile (its key), or nil
local function elementalAt(pos)
  local tile = g_map.getTile(pos)
  if not tile then return nil end
  for _, item in ipairs(tile:getItems() or {}) do
    local k = L.elementalKey(item:getId())
    if k then return k end
  end
  return nil
end

-- the lid of an elemental chest lifts, particles rise out of it, the lid goes back down: one overlay widget on the chest's tile
local openings = {}

local function playOpening(pos)
  local key = elementalAt(pos)
  if not key then return end
  local tile = g_map.getTile(pos)
  local w = g_ui.createWidget('ChestShowLight')
  w:setImageSource(L.openPath(key))
  w:setImageClip(string.format('0 0 %d %d', L.ART.w, L.ART.h))
  local tw, th = tileSize()
  local width, height, ml, mt = L.openBox(tw, th, spriteSize())
  w:resize(width, height)
  w:setMarginLeft(ml)
  w:setMarginTop(mt)
  tile:addOverlayWidget(w)
  local o = { w = w, tile = tile, at = now(), frame = 0 }
  openings[#openings + 1] = o
  local ev
  ev = cycleEvent(safe('opening', function()
    local f = alive(o.w) and L.openFrame(now() - o.at) or nil
    if not f then
      removeEvent(ev)
      if alive(o.w) then
        pcall(o.tile.removeOverlayWidget, o.tile, o.w)
        o.w:destroy()
      end
      for i, x in ipairs(openings) do
        if x == o then table.remove(openings, i) break end
      end
      return
    end
    if f ~= o.frame then
      o.frame = f
      o.w:setImageClip(L.clip(f))
    end
  end), 50)
end

local function onOpen(open)
  local key = L.key(open.pos)
  if chests[key] then chests[key].opened = true end
  local me = localPos()
  if enabled and hasWidgets() and me and me.z == open.pos.z then
    local e = lights[key]
    if not e then
      e = newLight({ pos = open.pos, kind = open.kind, rich = true, label = false })
      lights[key] = e
    end
    if alive(e.label) then e.label:destroy() end
    e.label = nil
    e.w:setImageSource(L.burstPath(open.kind))
    e.burstAt = now()
    e.frame = nil
    setFrame(e, 0)
    startAnim()
    safe('opening', playOpening)(open.pos)
  end
  local snd = modules.game_chaossound
  if snd and snd.playEvent then
    local d = me and math.max(math.abs(me.x - open.pos.x), math.abs(me.y - open.pos.y)) or 0
    pcall(snd.playEvent, 'chest', d)
  end
  local lb = modules.game_lootburst
  local fl = L.flights(open, me)
  if fl and lb and lb.onExplode then pcall(lb.onExplode, fl) end
  showReveal(open)
  refresh()
end

-- from game_chestaura (opcode 118)
function onServer(msg)
  local list = L.parseChests(msg)
  if list then
    chests = list
    refresh()
    return
  end
  local open = L.parseOpen(msg)
  if open and enabled then onOpen(open) end
end

-- ---------------------------------------------------------------- option and life
local function dropAll()
  for key in pairs(lights) do drop(key) end
  for key, pos in pairs(mutedKeys) do aura(pos, false, key) end
  mutedKeys = {}
  if animEvent then
    removeEvent(animEvent)
    animEvent = nil
  end
end

local function optionValue()
  local cs = modules.client_settings
  local ok, v = pcall(function() return cs and cs.getOption and cs.getOption(L.OPTION) end)
  return L.optionOn(ok and v or nil)
end

local function start()
  if enabled or not g_game.isOnline() then return end
  enabled = true
  refresh()
  if not maintainEvent then maintainEvent = cycleEvent(safe('maintain', maintain), 1000) end
end

local function stop()
  enabled = false
  if maintainEvent then
    removeEvent(maintainEvent)
    maintainEvent = nil
  end
  dropAll()
  hideReveal()
end

function onOption(name, value)
  if name ~= L.OPTION then return end
  if L.optionOn(value) then start() else stop() end
end

local function onGameStart()
  chests = {}
  if optionValue() then start() end
end

local function onGameEnd()
  stop()
  chests = {}
end

function getStats()
  local n, b = 0, 0
  for _, e in pairs(lights) do
    n = n + 1
    if e.burstAt then b = b + 1 end
  end
  local k = 0
  for _ in pairs(chests) do k = k + 1 end
  return { enabled = enabled, chests = k, lights = n, bursts = b, widgets = hasWidgets(), reveal = alive(reveal) }
end

function init()
  pcall(g_ui.importStyle, 'chestshow')
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  for _, o in ipairs(openings) do
    if alive(o.w) then
      pcall(o.tile.removeOverlayWidget, o.tile, o.w)
      o.w:destroy()
    end
  end
  openings = {}
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  stop()
end
