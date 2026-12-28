-- game_monsterbar: top-of-map health bar for the creature you are attacking, and the boss cast bar under it (the next
-- boss mechanic and its timer, action "mech" on the same opcode; monsterbarmech.lua).
-- The tier comes from the server (monster_tiers.lua, opcode 125); until the answer arrives the
-- bar looks like a normal monster's. It sits at the top of the part of the game view on screen
-- (monsterbarmath.lua): in the extended view the map panel starts above the window.

local OPCODE = 125
local S = MonsterBarStyle
-- O1045: a boss of ours by its pt-BR name in pt-BR (client_chaos_locale ChaosLocale.bossName), else the name as it came
local function bossName(n) local CL = rawget(_G, 'ChaosLocale'); return (CL and CL.bossName and CL.bossName(n)) or n end
local TRAIL_TICK = 30 -- ms

local window, current
local mechWindow, mechCast, mechEvent -- the boss cast bar (monsterbarmech.lua): its widget, the cast, its redraw
local MECH_TICK = 50 -- ms
local tierOf, modsOf, roleOf, levelOf, labelOf = {}, {}, {}, {}, {}
local askedOf = {} -- creature id -> true: the tier was asked for an oversized look (O351)
local trail, trailEvent, lastPercent -- the damage trail and the health it last saw

local function send(action, data)
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function themeFont(widget, role)
  local theme = modules.client_chaos_theme and modules.client_chaos_theme.ChaosTheme
  if theme and theme.applyFont then theme.applyFont(widget, role) end
end

local function setWidth(widget, px)
  widget:setVisible(px > 0)
  if px > 0 then widget:setWidth(px) end
end

local frame = S.frame('normal', false) -- the frame of the look on the bar (MonsterBarStyle.frame)

local function isMobile()
  return g_app and g_app.isMobile and g_app.isMobile() or false
end

-- the inside of the health well (monsterbar.otui barBack: 8 px of margin and 1 px of frame each side). Read from the bar,
-- not from the well: the well follows a new width only at the next layout.
local function fillWidth()
  local w = window and window:getWidth() or 0
  return w > 18 and w - 18 or 342
end

local NAME_SIDE = 30 -- the name box stays this far from the card's ends

local function textWidth(label)
  return label.getTextSize and label:getTextSize().width or label:getWidth()
end

local PLATE_PAD = 16 -- a little air on both sides of the name

-- the width of `text` in `label`'s font (the label keeps the text it ends with)
local function measureWith(label)
  return function(text)
    label:setText(text)
    return textWidth(label)
  end
end

local function fitPlate(plate, label, minW, maxW)
  local w = textWidth(label) + PLATE_PAD
  plate:setWidth(math.max(minW, math.min(maxW, w)))
end

local function setMods(mods)
  local box = window:getChildById('mods')
  box:destroyChildren()
  for _, name in ipairs(type(mods) == 'table' and mods or {}) do
    local image, tip = S.mod(name)
    local chip = g_ui.createWidget('MonsterBarModChip', box)
    chip:setImageSource(image)
    chip:setTooltip(tr(tip)) -- run-time key: the chip texts of monsterbarstyle.lua S.MODS are in pt_br.lua
  end
  box:setVisible(box:getChildCount() > 0)
end

local function shownRect(id)
  local w = rootWidget:recursiveGetChildById(id)
  return w and w:isVisible() and w:getRect() or nil
end

-- the map panel, the part of it that is on screen (MonsterBarMath.screenLimits, up to the minimap) and the character
-- plate (game_chaoshud) when it shows; nil before the game shows
local function view()
  local gi = modules.game_interface
  local mapPanel = window and window:getParent()
  local root = gi and gi.getRootPanel and gi.getRootPanel()
  if not mapPanel or not root then
    return nil
  end
  local panel = mapPanel:getRect()
  local limits = MonsterBarMath.screenLimits(root:getRect(), function(id)
    local w = root:getChildById(id)
    if w and w:isVisible() and w:getWidth() > 0 and w:getHeight() > 0 then
      return w:getRect()
    end
  end)
  return panel, MonsterBarMath.clipMap(panel, limits, shownRect('minimapWindow')), shownRect('chaosHud')
end

-- the bar's width for the look and the view, and the notches on it
local function fitFrame(panel, limits, plate)
  local least = S.leastWidth(frame, isMobile()) + 2 * frame.side
  local room = panel and MonsterBarMath.rowRoom(panel, limits, plate, least) or nil
  local width = S.fitWidth(frame, isMobile(), room)
  if window:getWidth() == width then
    return false
  end
  window:setWidth(width)
  return true
end

local function placeMarks()
  for i = 1, S.MAX_MARKS do
    local mark = window:getChildById('mark' .. i)
    local x = S.markX(i, frame.marks, fillWidth())
    mark:setVisible(x ~= nil)
    if x then
      mark:setMarginLeft(x) -- the well's 1 px frame and the notch's half width cancel out
    end
  end
end

-- the plaque, the crest, the width and the notches of a look (O1220)
local function dressFrame(key)
  frame = S.frame(key, isMobile())
  local plaque = window:getChildById('plaque')
  plaque:setImageSource(frame.plaque)
  plaque:setImageBorderLeft(frame.border)
  plaque:setImageBorderRight(frame.border)
  plaque:setHeight(frame.height)
  plaque:setMarginTop(-frame.rise)
  plaque:setMarginLeft(-frame.side)
  plaque:setMarginRight(-frame.side)
  local crest = window:getChildById('crest')
  if frame.crest then
    crest:setImageSource(frame.crest)
  end
  crest:setVisible(frame.crest ~= nil)
  fitFrame(view())
  placeMarks()
end

-- the whole bar for `info` = { name, tier, role, label, level, mods } (also used by preview())
local function paintInfo(info)
  local key = S.key(info.tier, info.role)
  local colors = S.colors(key)
  dressFrame(key)
  local nameMax = window:getWidth() - 2 * NAME_SIDE
  window:getChildById('frame'):setBackgroundColor(colors.line)
  local name = window:getChildById('name')
  -- a long title drops its tag (the frame tells the tier); a name too long for the plate is cut with '...'
  name:setText(S.fitTitle(key, info.label, info.name, measureWith(name), nameMax - PLATE_PAD))
  name:setColor(colors.name)
  local plate = window:getChildById('namePlate')
  fitPlate(plate, name, 120, nameMax)
  -- no level plate left of the name: the name already ends in the level ("Rat [2]"), the plate showed it twice
  window:getChildById('levelPlate'):setVisible(false)
  window:getChildById('level'):setVisible(false)
  setMods(info.mods)
end

local function paint(creature)
  if not window or creature ~= current then
    return
  end
  local id = creature:getId()
  paintInfo({ name = bossName(creature:getName()), tier = tierOf[id] or 'normal', role = roleOf[id], label = labelOf[id],
    level = levelOf[id], mods = modsOf[id] })
end

local function drawHealth(percent)
  setWidth(window:getChildById('fill'), S.fillWidth(percent, fillWidth()))
  setWidth(window:getChildById('trail'), S.fillWidth(trail and trail.value or percent, fillWidth()))
  window:getChildById('percent'):setText(S.percentText(percent))
end

local function stopTrail()
  if trailEvent then
    removeEvent(trailEvent)
    trailEvent = nil
  end
end

-- the damage trail shrinks toward the health (MonsterBarStyle.trailStep) while the bar shows
local function runTrail()
  if trailEvent then
    return
  end
  trailEvent = cycleEvent(function()
    if not window or not current or not trail then
      stopTrail()
      return
    end
    local health = current:getHealthPercent()
    local moving
    trail, moving = S.trailStep(trail, health, TRAIL_TICK)
    setWidth(window:getChildById('trail'), S.fillWidth(trail.value, fillWidth()))
    if not moving then
      stopTrail()
    end
  end, TRAIL_TICK)
end

-- the outfit anchors of the pair (client_chaos_charselect/outfit_anchors.lua; that module is sandboxed, so its table is
-- reached through `modules`), nil when not loaded
local function anchorOf(creature)
  local m = modules and modules.client_chaos_charselect
  local anchors = m and m.CharSelectAnchors
  local ok, outfit = pcall(function() return creature:getOutfit() end)
  return anchors and ok and type(outfit) == 'table' and anchors[outfit.type] or nil
end

local function lookOf(creature)
  local ok, outfit = pcall(function() return creature:getOutfit() end)
  return ok and type(outfit) == 'table' and outfit.type or nil
end

-- the draw size (needs base patch 0020, Creature:setDrawScale): bosses bigger, oversized ordinary monsters smaller (O351,
-- MonsterBarMath.drawScale)
local function scaleCreature(creature, tier, role)
  if creature and creature.setDrawScale and creature:isMonster() then
    creature:setDrawScale(MonsterBarMath.drawScale(anchorOf(creature), tier, role, lookOf(creature)))
  end
end

-- in-world label: modifiers on a line above the name, name (and the engine's small bar) coloured by tier
local function labelCreature(creature, tier, mods, role)
  if not creature then
    return
  end
  scaleCreature(creature, tier, role)
  local st = S.STYLES[S.key(tier, role)]
  if not st.world then
    return
  end
  creature:setInformationColor(st.world)
  if mods and #mods > 0 then
    -- two modifiers per line keeps the label about as wide as the monster's name
    local lines = {}
    for i = 1, #mods, 2 do
      lines[#lines + 1] = mods[i + 1] and (mods[i] .. ' - ' .. mods[i + 1]) or mods[i]
    end
    -- the bordered Chaos font: on grass, blood or spell effects the thin coloured text was hard to read (beta 2026-10-20)
    creature:setTitle(table.concat(lines, '\n'), 'chaos-outline-11px', st.world)
  end
end

-- at the top of the part of the game view that is on screen (MonsterBarMath.place)
local function place()
  local panel, limits, plate = view()
  if not panel then
    return
  end
  if fitFrame(panel, limits, plate) then
    placeMarks()
    if lastPercent then
      drawHealth(lastPercent)
    end
  end
  local avoid = {}
  if plate then
    avoid[#avoid + 1] = plate
  end
  local top, offset = MonsterBarMath.place(panel, limits, window:getWidth() + 2 * (frame.gap and frame.side or 0),
    window:getHeight(), frame.gap, avoid, MonsterBarMath.GAP)
  if window:getMarginTop() ~= top then
    window:setMarginTop(top)
  end
  if window:getMarginLeft() ~= offset then
    window:setMarginLeft(offset)
  end
end

-- the map panel moves and resizes with the window, the extended view and the side panels: place again a frame later
local placeEvent
local function schedulePlace()
  if placeEvent then
    return
  end
  placeEvent = scheduleEvent(function()
    placeEvent = nil
    if window and window:isVisible() then
      place()
    end
  end, 50)
end

-- a notice at the top centre came or went (game_savewatch): place the bar again under what is there now
function relayout()
  schedulePlace()
end

local function updateHealth(creature, percent)
  if not window or creature ~= current then
    return
  end
  trail = S.trailHit(trail, lastPercent or percent, percent)
  lastPercent = percent
  drawHealth(percent)
  if trail.value > percent then
    runTrail()
  end
  if percent <= 0 then
    window:hide()
    stopTrail()
  end
end

local function onAttackingCreatureChange(creature)
  current = nil
  stopTrail()
  if not window then
    return
  end
  if not creature or not creature:isMonster() then
    window:hide()
    return
  end
  current = creature
  local percent = creature:getHealthPercent()
  trail, lastPercent = { value = percent, hold = 0 }, percent
  paint(creature)
  drawHealth(percent)
  place()
  window:show()
  -- asked on every new target, not only the first: the level after the name can change after the first answer (a
  -- waystone tier, a summon following its owner), and the chip must show the same level as the name
  send('query', { cid = creature:getId() })
end

-- the boss cast bar: under the monster bar while it shows, else in its place
local function placeMech()
  if not mechWindow then
    return
  end
  if window then
    place() -- the monster bar's margins for the current view, also while it is hidden (no target yet)
  end
  local top, left = MonsterBarMech.margins(window and window:isVisible(), window and window:getMarginTop() or 44,
    window and window:getMarginLeft() or 0, window and window:getHeight() or nil)
  mechWindow:setMarginTop(top)
  mechWindow:setMarginLeft(left)
end

local function stopMech()
  if mechEvent then
    removeEvent(mechEvent)
    mechEvent = nil
  end
end

local function drawMech()
  if not mechWindow then
    return
  end
  local now = g_clock.millis()
  local st = MonsterBarMech.state(mechCast, now)
  if not st.visible then
    mechWindow:hide()
    mechCast = nil
    stopMech()
    return
  end
  local fill = mechWindow:getChildById('fill')
  fill:setWidth(math.max(0, MonsterBarMech.fillWidth(mechCast, now, mechWindow:getWidth() - 2)))
  fill:setBackgroundColor(MonsterBarMech.color(mechCast.kind))
  mechWindow:getChildById('text'):setText(MonsterBarMech.text(mechCast, now))
  placeMech()
  mechWindow:show()
end

local function onMech(data)
  local cast = MonsterBarMech.start(data, g_clock.millis())
  if not cast then
    return
  end
  mechCast = MonsterBarMech.pick(mechCast, cast, g_clock.millis())
  drawMech()
  if not mechEvent then
    mechEvent = cycleEvent(drawMech, MECH_TICK)
  end
end

local function onExtendedOpcode(protocol, opcode, buffer)
  local ok, msg = pcall(json.decode, buffer)
  if ok and type(msg) == 'table' and (msg.action == 'floor' or msg.action == 'floorclear') then
    -- O549: the floor marks of a boss attack belong to game_telegraph (it says hello on this opcode and draws them)
    local telegraph = rawget(_G, 'ChaosTelegraphClient')
    if telegraph then telegraph.onMessage(msg) end
    return
  end
  if ok and type(msg) == 'table' and msg.action == 'mech' and type(msg.data) == 'table' then
    onMech(msg.data)
    return
  end
  if not ok or type(msg) ~= 'table' or msg.action ~= 'info' or type(msg.data) ~= 'table' then
    return
  end
  local d = msg.data
  tierOf[d.cid] = d.tier
  modsOf[d.cid] = d.mods
  roleOf[d.cid] = d.role
  labelOf[d.cid] = d.label
  levelOf[d.cid] = d.level or levelOf[d.cid]
  labelCreature(g_map.getCreatureById(d.cid), d.tier, d.mods, d.role)
  if current and current:getId() == d.cid then
    paint(current)
    drawHealth(lastPercent or current:getHealthPercent()) -- the answer can bring another look: another width and place
    place()
  end
end

-- what the server named for a creature id: tier ('normal' .. 'boss'), role ('guardian' | 'omen' | nil); the tier is nil
-- until the answer arrives. game_autotarget (the helper's Auto Target priority) reads it and asks for the unnamed ones.
function tierInfo(cid)
  return tierOf[cid], roleOf[cid]
end

function requestInfo(cid)
  send('query', { cid = cid })
end

-- the tier queries of oversized looks go out at most ASK_PER_TICK every ASK_TICK ms: a crowd in view at login sent one
-- each in a burst and the server dropped the client over its packet limit (live check 2026-10-31)
local ASK_TICK, ASK_PER_TICK = 250, 1
local askQueue, askEvent = {}, nil
local function drainAsks()
  askEvent = nil
  for _ = 1, ASK_PER_TICK do
    local id = table.remove(askQueue, 1)
    if not id then
      return
    end
    if g_map.getCreatureById(id) then
      send('query', { cid = id })
    end
  end
  if #askQueue > 0 then
    askEvent = scheduleEvent(drainAsks, ASK_TICK)
  end
end
local function askLater(id)
  askQueue[#askQueue + 1] = id
  if not askEvent then
    askEvent = scheduleEvent(drainAsks, ASK_TICK)
  end
end

local function onAppear(creature)
  local id = creature:getId()
  if tierOf[id] then
    labelCreature(creature, tierOf[id], modsOf[id], roleOf[id])
  elseif creature:isMonster() and MonsterBarMath.isOversized(anchorOf(creature)) then
    -- shrunk until the server says what it is: a boss's answer brings it back to boss size (O351)
    scaleCreature(creature, nil, nil)
    -- once per creature: onAppear fires at every step into view, and the server drops a client over its packet limit
    if not askedOf[id] then
      askedOf[id] = true
      askLater(id)
    end
  end
end

-- a monster whose look changes is sized again for the new look: Malgrath is hidden (look 0) while its rise and its attacks
-- play and keeps its own size when it shows again (MonsterBarMath.NATIVE_LOOKS)
local function onOutfitChange(creature)
  if not (creature and creature.isMonster and creature:isMonster()) then
    return
  end
  local id = creature:getId()
  if tierOf[id] or MonsterBarMath.isOversized(anchorOf(creature)) then
    scaleCreature(creature, tierOf[id], roleOf[id])
  end
end

local function onDisappear(creature)
  -- tier info stays cached (a monster that walks out of view and back keeps its label)
  if creature == current then
    current = nil
    if window then
      window:hide()
    end
  end
end

local function onGameEnd()
  tierOf, modsOf, roleOf, levelOf, labelOf = {}, {}, {}, {}, {}
  askedOf, askQueue = {}, {}
  if askEvent then
    removeEvent(askEvent)
    askEvent = nil
  end
  current = nil
  stopTrail()
  stopMech()
  mechCast = nil
  if mechWindow then
    mechWindow:hide()
  end
  if window then
    window:hide()
  end
end

function init()
  window = g_ui.loadUI('monsterbar', modules.game_interface.getMapPanel())
  mechWindow = g_ui.loadUI('monsterbarmech', modules.game_interface.getMapPanel())
  themeFont(window:getChildById('name'), 'heading')
  themeFont(window:getChildById('level'), 'heading')
  -- an obstacle for the HUD panels the player moves (game_hudmove): none lands on the target's bar
  local hm = rawget(_G, 'ChaosHudMove')
  if hm then
    hm.register(window, 'monsterBar')
    hm.register(mechWindow, 'monsterBarMech')
  end
  connect(modules.game_interface.getMapPanel(), { onGeometryChange = schedulePlace })
  ProtocolGame.registerExtendedOpcode(OPCODE, onExtendedOpcode)
  connect(g_game, { onAttackingCreatureChange = onAttackingCreatureChange, onGameEnd = onGameEnd })
  connect(Creature, { onHealthPercentChange = updateHealth, onAppear = onAppear, onDisappear = onDisappear,
    onOutfitChange = onOutfitChange })
end

function terminate()
  disconnect(g_game, { onAttackingCreatureChange = onAttackingCreatureChange, onGameEnd = onGameEnd })
  disconnect(Creature, { onHealthPercentChange = updateHealth, onAppear = onAppear, onDisappear = onDisappear,
    onOutfitChange = onOutfitChange })
  ProtocolGame.unregisterExtendedOpcode(OPCODE)
  stopTrail()
  stopMech()
  local hm = rawget(_G, 'ChaosHudMove')
  if hm then
    if window then hm.unregister(window) end
    if mechWindow then hm.unregister(mechWindow) end
  end
  if mechWindow then
    mechWindow:destroy()
    mechWindow = nil
  end
  if placeEvent then
    removeEvent(placeEvent)
    placeEvent = nil
  end
  if window then
    local mapPanel = window:getParent()
    if mapPanel then
      disconnect(mapPanel, { onGeometryChange = schedulePlace })
    end
    window:destroy()
    window = nil
  end
end

-- the bar with made-up data, for screenshots and checks from a terminal (no target needed):
-- preview({ name = 'Dragon', tier = 'legendary', level = 245, mods = { 'Blazing' }, percent = 70, trail = 85 })
function preview(info)
  if not window then
    return
  end
  if not info then
    window:hide()
    return
  end
  stopTrail()
  current = nil
  paintInfo(info)
  trail, lastPercent = { value = info.trail or info.percent or 100, hold = 0 }, info.percent or 100
  drawHealth(info.percent or 100)
  place()
  window:show()
end

-- the cast bar with made-up data, for screenshots: previewMech({ boss = 'Kaelgor', label = 'Meteor Rain', ms = 2500,
-- kind = 'telegraph' }); nil hides it
function previewMech(data)
  if not data then
    mechCast = nil
    if mechWindow then mechWindow:hide() end
    stopMech()
    return
  end
  onMech(data)
end
