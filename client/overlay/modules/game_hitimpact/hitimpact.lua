-- game_hitimpact: the weight of a hit (O1093; client/MANIFEST.md "Weight of a hit"). The rules and numbers are in
-- impact_logic.lua. Three things, all of them only a picture:
--   knock   a creature that takes a blow is thrown a few pixels away from it and springs back (g_client.knockCreature of base
--           patch 0267; an older client keeps the 1-2 pixel recoil of 0151);
--   lunge   you lean into a blow on a monster next to you (the same call on your own character, not while you walk);
--   sparks  a burst over the struck body in the colour of the damage: a UIWidget on the tile (Tile:addOverlayWidget, base
--           patch 0041) that plays its strip once. Only your own hits; game_visualfx hands the kill over (onKillStop).
-- Option hitImpact (Options > Graphics > Effects "Heavy hits"); the strength is the slider of the hit stop. With the
-- accessibility option Reduced flash the sparks stay away and the bodies still move. One timer, only while a spark lives.
local I = HitImpactLogic

local handlers = {}
local option = nil          -- read once and kept; onOption refreshes it
local knockGate, sparkGate, lungeGate = I.newGate(), I.newGate(), I.newGate()
local sparks = {}           -- oldest first: {w, tile, pos, kind, row, at, ox, oy, tiles}
local tickEvent = nil
local warned = false

local function now() return g_clock.millis() end

local function enabled()
  if option == nil then
    local cs = modules.client_settings
    local ok, v = false, nil
    if cs and cs.getOption then ok, v = pcall(cs.getOption, 'hitImpact') end
    option = I.optionOn(ok and v or nil)
    if ok and v == false then option = false end
  end
  return option
end

local function intensity()
  local vfx = modules.game_visualfx
  if vfx and vfx.impactIntensity then
    local ok, v = pcall(vfx.impactIntensity)
    if ok then return v end
  end
  return I.DEFAULT_INTENSITY
end

local function reducedFlash()
  local a = rawget(_G, 'ChaosAccess')
  if type(a) ~= 'table' or type(a.flashMs) ~= 'function' then return false end
  local ok, ms = pcall(a.flashMs, 80)
  return ok and (tonumber(ms) or 80) < 80
end

local function knock(id, dx, dy, px, hold)
  if px <= 0 or not (g_client and g_client.knockCreature) then return end
  pcall(g_client.knockCreature, id, dx, dy, px, hold or 0)
end

local function lookWidth(creature)
  local ok, w = pcall(function()
    local t = g_things.getThingType(creature:getOutfit().type, ThingCategoryCreature)
    return t and t:getWidth()
  end)
  return ok and tonumber(w) or 1
end

-- ---------------------------------------------------------------- the sparks
local function canDraw()
  return Tile and Tile.addOverlayWidget ~= nil and g_ui ~= nil
end

local function drop(s)
  if s.w and not s.w:isDestroyed() then
    if s.tile then pcall(s.tile.removeOverlayWidget, s.tile, s.w) end
    s.w:destroy()
  end
  s.w = nil
end

local function clearSparks()
  for _, s in ipairs(sparks) do drop(s) end
  sparks = {}
  if tickEvent then removeEvent(tickEvent); tickEvent = nil end
end

local function tileSize()
  local gi = modules.game_interface
  local panel = gi and gi.getMapPanel and gi.getMapPanel()
  local vd = panel and panel:getVisibleDimension()
  local r = panel and panel:getRect()
  if not vd or not r or vd.width <= 0 or vd.height <= 0 then return 64, 64 end
  local w, h = r.width / vd.width, r.height / vd.height
  if panel:isKeepAspectRatioEnabled() then w = math.min(w, h); h = w end
  return w, h
end

local function spriteSize()
  local ok, s = pcall(function() return g_sprites.spriteSize() end)
  return ok and tonumber(s) or 32
end

-- the size and place of a spark for the map's zoom, and its tile again when the engine let the widget go
local function place(s, tw, th)
  local a = I.ART[s.kind]
  local w = math.floor(tw * s.tiles + 0.5)
  local h = math.floor(w * a.h / a.w + 0.5)
  if s.pw ~= w or s.ph ~= h then
    s.pw, s.ph = w, h
    s.w:resize(w, h)
    local ml, mt = I.margins(tw, th, s.ox, s.oy, spriteSize())
    s.w:setMarginLeft(ml)
    s.w:setMarginTop(mt)
  end
  if not s.tile or not s.tile:hasOverlayWidget(s.w) then
    s.tile = g_map.getTile(s.pos)
    if s.tile then s.tile:addOverlayWidget(s.w) end
  end
end

local function tick()
  local t = now()
  local tw, th = tileSize()
  for i = #sparks, 1, -1 do
    local s = sparks[i]
    local frame = I.frame(s.kind, t - s.at)
    if not frame or s.w:isDestroyed() then
      drop(s)
      table.remove(sparks, i)
    else
      if frame ~= s.frame then
        s.frame = frame
        s.w:setImageClip(I.clip(s.kind, frame, s.row))
      end
      place(s, tw, th)
    end
  end
  if #sparks == 0 and tickEvent then removeEvent(tickEvent); tickEvent = nil end
end

local function spark(kind, pos, row, tint, width)
  if not canDraw() or not pos or reducedFlash() then return end
  if #sparks >= I.MAX_ALIVE then
    if kind == 'hit' then return end
    drop(table.remove(sparks, 1))
  end
  local w = g_ui.createWidget('UIWidget')
  w:setPhantom(true)
  w:setImageSource(I.DIR .. I.ART[kind].file)
  w:setImageSmooth(false)
  w:setImageColor(tint)
  w:setImageClip(I.clip(kind, 0, row))
  local ox, oy = I.bodyOffset(width)
  local s = { w = w, pos = pos, kind = kind, row = row, at = now(), frame = 0, ox = ox, oy = oy, tiles = I.sparkTiles(kind, width) }
  sparks[#sparks + 1] = s
  local tw, th = tileSize()
  place(s, tw, th)
  if not tickEvent then tickEvent = cycleEvent(tick, I.TICK_MS) end
end

-- ---------------------------------------------------------------- the hooks
-- the number's own colour: game_damagescatter may already have turned it white for its pixel fonts
local function colourOf(thing)
  local m = modules.game_damagescatter
  if m and m.impactColour then
    local ok, c = pcall(m.impactColour, thing)
    if ok and c then return c end
  end
  return thing and thing.getColor and thing:getColor() or nil
end

local lastTint = {}   -- the last blow of yours: {tint, creature id}, the colour of the kill that follows it

local function impact(thing, mode, typeId, value, percent, creatureId, pos)
  if not creatureId or creatureId == 0 or (tonumber(value) or 0) <= 0 then return end
  local power = intensity()
  local px, hold = I.knock(mode, typeId, percent, power)
  if px <= 0 then return end
  local creature = g_map.getCreatureById(creatureId)
  if not creature then return end
  local player = g_game.getLocalPlayer()
  local mine = mode == I.MODE.DAMAGE_DEALT and player and player:getId() ~= creatureId
  local at = creature:getPosition() or pos
  -- where the blow comes from: you, or for a hit on you the monster you fight
  local from = player and player:getPosition() or nil
  if player and player:getId() == creatureId then
    local foe = g_game.getAttackingCreature()
    from = foe and foe:getPosition() or nil
  elseif not mine then
    from = nil
  end
  local dx, dy = I.vector(from, at)
  local crit = typeId == I.TYPE.CRITICAL
  local t = now()
  if dx and I.pass(knockGate, t, creatureId, crit and 0 or I.KNOCK.gap) then knock(creatureId, dx, dy, px, hold) end
  if not mine then return end
  local kind = I.sparkFor(mode, typeId)
  local tint = I.tint(colourOf(thing))
  lastTint = { tint = tint, id = creatureId }
  if kind and I.pass(sparkGate, t, creatureId, crit and 0 or I.SPARK_GAP) then
    spark(kind, at, dx and I.heading(dx, dy) or creatureId % 8, tint, lookWidth(creature))
  end
  if dx and I.adjacent(dx, dy) and not player:isWalking() and I.pass(lungeGate, t, 0, I.LUNGE.gap) then
    knock(player:getId(), dx, dy, I.lunge(typeId, power), 0)
  end
end

local function onImpactText(thing, text, mode, typeId, value, percent, creatureId, pos)
  if not enabled() then return false end
  local ok, err = pcall(impact, thing, mode, typeId, value, percent, creatureId, pos)
  if not ok and not warned then
    warned = true
    g_logger.warning('[hitimpact] ' .. tostring(err))
  end
  return false
end

-- game_visualfx: your killing blow on `pos`
function onKill(creatureId, pos)
  if not enabled() or I.factor(intensity()) <= 0 then return end
  local creature = creatureId and g_map.getCreatureById(creatureId) or nil
  local tint = lastTint.id == creatureId and lastTint.tint or I.tint(nil)
  pcall(spark, 'kill', pos, 0, tint, creature and lookWidth(creature) or 1)
end

-- the option's apply (client_settings dataset.lua, base patch 0267)
function onOption(name, value)
  if name ~= 'hitImpact' then return end
  option = I.optionOn(value)
  if not option then
    clearSparks()
    if g_client and g_client.clearCreatureKnocks then pcall(g_client.clearCreatureKnocks) end
  end
end

local function onGameStart()
  option = nil
  knockGate, sparkGate, lungeGate = I.newGate(), I.newGate(), I.newGate()
  lastTint = {}
end

local function onGameEnd()
  clearSparks()
  if g_client and g_client.clearCreatureKnocks then pcall(g_client.clearCreatureKnocks) end
end

function init()
  handlers.map = { onImpactText = onImpactText }
  handlers.game = { onGameStart = onGameStart, onGameEnd = onGameEnd }
  connect(g_map, handlers.map)
  connect(g_game, handlers.game)
end

function terminate()
  disconnect(g_map, handlers.map)
  disconnect(g_game, handlers.game)
  onGameEnd()
end
