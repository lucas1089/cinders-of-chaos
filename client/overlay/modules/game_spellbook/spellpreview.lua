-- The spell preview of the Spellbook (O890; rules spellpreview_core.lua, data spellpreview_data.lua from
-- client/tools/gen_spell_previews.py; client/MANIFEST.md "Spell previews (O890)").
--
-- In the "Area of effect" box the selected spell plays in a loop on a tiny stage: floor tiles (the hit tiles in the
-- spell's colour), the caster (the character's own look, facing east), a troll as the target when the spell reaches out,
-- and the spell's effects and projectiles from the client's own sprites at the tiles and times its script sends them. The
-- button in the box's corner switches between the preview and the plain area grid (g_settings `chaosSpellPreview`, on).
-- A spell with no preview row (a stock spell, a spell that sends nothing) shows the grid. No video, no picture file: the
-- sprites are the pair's (g_things / UISprite, the way game_lookpreview plays its effects). Not run in a client.

-- a ChaosKit token (client_chaos_theme kit_tokens.lua), the hex when the theme is not loaded (UI revamp batch 2)
local function kit(name, hex) local K = rawget(_G, 'ChaosKit'); return (K and K.color and K.color(name, hex)) or hex end
SpellPreview = SpellPreview or {}
local S = SpellPreview
local P = ChaosSpellPreviewCore

local TICK_MS = 40
local SETTING = 'chaosSpellPreview'
local TARGET_LOOK = 15 -- a troll
local FLOOR, FLOOR_EDGE = kit('surface.raised', '#26201b'), kit('surface.inset', '#0c0a08')

local stage        -- the stage widget in the area box
local state        -- {spell, tl, L, holders, started}
local tickEvent
local things = {}

local function alive(w)
  return w ~= nil and not w:isDestroyed()
end

local function num(v) return tonumber(v) or 0 end

function S.enabled()
  local ok, has = pcall(g_settings.exists, SETTING)
  if not ok or not has then return true end
  local ok2, v = pcall(g_settings.getBoolean, SETTING)
  return not ok2 or v ~= false
end

function S.setEnabled(on)
  pcall(g_settings.set, SETTING, on and true or false)
end

-- the thing data of an effect or a projectile (size, patterns, phases, sprite ids), read once per id
local function readThing(kind, id)
  local key = kind .. tostring(id)
  if things[key] ~= nil then return things[key] or nil end
  local info = false
  local ok, t = pcall(function()
    return g_things.getThingType(id, kind == 'm' and ThingCategoryMissile or ThingCategoryEffect)
  end)
  if ok and t then
    local function get(m, d)
      if not t[m] then return d end
      local okm, v = pcall(t[m], t)
      return okm and v ~= nil and v or d
    end
    local sprites = get('getSprites', {})
    if type(sprites) == 'table' and #sprites > 0 then
      info = { w = get('getWidth', 1), h = get('getHeight', 1), layers = get('getLayers', 1),
        px = get('getNumPatternX', 1), py = get('getNumPatternY', 1), pz = get('getNumPatternZ', 1),
        phases = get('getAnimationPhases', 1), dispX = get('getDisplacementX', 0), dispY = get('getDisplacementY', 0),
        sprites = sprites }
    end
  end
  things[key] = info
  return info or nil
end

local function stopTick()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
end

function S.clear()
  stopTick()
  if alive(stage) then stage:destroyChildren() stage:hide() end
  state = nil
end

local function spriteWidget(parent)
  local ok, w = pcall(g_ui.createWidget, 'UISprite', parent)
  if not ok or not w then return nil end
  w:setPhantom(true)
  w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  w:addAnchor(AnchorTop, 'parent', AnchorTop)
  return w
end

local function placed(parent, style, L, x, y, w, h)
  local wd = g_ui.createWidget(style, parent)
  wd:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  wd:addAnchor(AnchorTop, 'parent', AnchorTop)
  wd:setMarginLeft(L.tileX + x * L.T)
  wd:setMarginTop(L.tileY + y * L.T)
  wd:setSize({ width = w or L.T, height = h or L.T })
  return wd
end

local function creature(parent, L, x, y, outfit, dir)
  local c = placed(parent, 'SpellPreviewCreature', L, x, y)
  pcall(c.setOutfit, c, outfit)
  local cr = c.getCreature and c:getCreature()
  if cr and cr.setDirection then pcall(cr.setDirection, cr, dir) end
  return c
end

local function holder(item)
  local info = readThing(item.kind, item.id)
  if not info then return nil end
  local h = { info = info, tiles = {} }
  for th = 0, math.max(1, num(info.h)) - 1 do
    for tw = 0, math.max(1, num(info.w)) - 1 do
      local w = spriteWidget(state.fx)
      if w then
        w:setVisible(false)
        h.tiles[#h.tiles + 1] = { w = tw, h = th, widget = w, sprite = 0 }
      end
    end
  end
  return h
end

local function tick()
  tickEvent = nil
  if not state or not alive(stage) or not stage:isVisible() then return end
  local L = state.L
  local now = g_clock.millis() - state.started
  local playing = {}
  for _, a in ipairs(P.activeAt(state.tl, now)) do
    local it = a.item
    local h = state.holders[it]
    if h == nil then
      h = holder(it) or false
      state.holders[it] = h
    end
    if h then
      playing[it] = true
      local info = h.info
      local ox, oy, pxp, pyp = P.place(a)
      if not pxp then
        -- an effect's pattern follows its tile (Effect::draw: position % patterns)
        pxp, pyp = ox % math.max(1, num(info.px)), oy % math.max(1, num(info.py))
      end
      local phase = P.phaseAt(it, a.ms, info.phases)
      for _, t in ipairs(h.tiles) do
        local id = P.spriteAt(info, t.w, t.h, 0, pxp % math.max(1, num(info.px)), pyp % math.max(1, num(info.py)), 0, phase)
        if id ~= t.sprite then
          t.sprite = id
          if id > 0 then t.widget:setSpriteId(id) end
        end
        local x, y = P.tilePixel(L, ox, oy, t.w, t.h, info.dispX, info.dispY)
        t.widget:setMarginLeft(x)
        t.widget:setMarginTop(y)
        t.widget:setSize({ width = L.T, height = L.T })
        t.widget:setVisible(id > 0)
      end
    end
  end
  for it, h in pairs(state.holders) do
    if h and not playing[it] then
      for _, t in ipairs(h.tiles) do t.widget:setVisible(false) end
    end
  end
  tickEvent = scheduleEvent(tick, TICK_MS)
end

-- play `spell` (a Spellbook entry: id, area, center, target, element colour `hit`) in the box; false when it has no preview
-- (the caller shows the grid then)
function S.show(box, spell, hitColor)
  S.clear()
  if not S.enabled() or type(spell) ~= 'table' then return false end
  local steps, dist = P.stepsOf(ChaosSpellPreviewData, spell.id)
  if not steps then return false end
  stage = box:getChildById('previewStage')
  if not alive(stage) then return false end
  local area = P.areaTiles(spell, dist)
  local tl = P.timeline(steps, area, function(kind, id)
    local info = readThing(kind, id)
    return info and info.phases or 1
  end)
  if #tl.items == 0 then return false end
  local target = P.hasTarget(spell, steps) and { x = dist, y = 0 } or nil
  local x0, y0, x1, y1 = P.extent(tl, function(kind, id)
    local info = readThing(kind, id)
    return info and info.w or 1, info and info.h or 1
  end, target, area)
  local L = P.layout(x0, y0, x1, y1, stage:getWidth(), stage:getHeight())
  stage:show()
  local floorLayer = g_ui.createWidget('SpellPreviewLayer', stage)
  floorLayer:fill('parent')
  for _, t in ipairs(P.floor(L, area)) do
    local w = placed(floorLayer, 'SpellPreviewTile', L, t.x, t.y, L.T - 1, L.T - 1)
    w:setBackgroundColor(t.hit and ((hitColor or kit('danger', '#a8321f')) .. '66') or FLOOR)
    w:setBorderColor(FLOOR_EDGE)
  end
  local who = g_ui.createWidget('SpellPreviewLayer', stage)
  who:fill('parent')
  local player = g_game.getLocalPlayer()
  local outfit = player and player:getOutfit() or { type = 128 }
  creature(who, L, 0, 0, outfit, East)
  if target then creature(who, L, target.x, target.y, { type = TARGET_LOOK }, West) end
  local fx = g_ui.createWidget('SpellPreviewLayer', stage)
  fx:fill('parent')
  state = { spell = spell, tl = tl, L = L, holders = {}, started = g_clock.millis(), fx = fx }
  tickEvent = scheduleEvent(tick, 1)
  return true
end

-- the window hid / showed again: the loop stops and goes on
function S.pause()
  stopTick()
end

function S.resume()
  if state and not tickEvent then tickEvent = scheduleEvent(tick, 1) end
end

function S.terminate()
  S.clear()
  stage = nil
  things = {}
end
