-- Fixed side panel (O1199, owner 2026-12-27: a player asked for the equipment, the backpack and the skills always on
-- screen, with an option to turn it off). Under the minimap, at the right edge, on a computer only. It draws the bag of
-- game_bagpanel (the page chosen there: backpack, a bag in it, a pouch), so a move, a use, a drag and a drop are the
-- bag panel's own. The inventory window and the side dock show the same bag bigger and take its place while they are open.
-- Options > Interface > "Fixed side panel" (option fixedPanel, base patch 0274; on by default).
-- O1219 (owner 2026-12-28: "coloque uma seta pra puxar ele e um ícone de pin pra deixar ele fixo"): a tab at the panel's left
-- edge. The arrow pulls it out of the screen's edge and puts it back; the pin is the option: pinned it stays out.
local S = FixedSidePanelCore
local TICK_MS = 300
local SLIDE_MS = 25
local MUTED, AMBER, LIGHT = '#b5a68e', '#ec8233', '#f0e4d0'
local panel, tickEvent, view, built
local page, lastBag = 0, nil
local handle, slideEvent, cover
local st -- the arrow and the pin: S.start
local lastMini -- the minimap hides while a window is open: the panel keeps its place

local function alive(w) return w and not w:isDestroyed() end

local function bag() return modules.game_bagpanel end

local function dock()
  local m = modules.game_chaosdock
  return m and rawget(m, 'ChaosDock') or nil
end

local function option()
  local m = modules.client_settings
  local v = m and m.getOption and m.getOption('fixedPanel')
  return v ~= false
end

local function visibleRect(w)
  return alive(w) and w:isVisible() and w:getRect() or nil
end

-- a window over the whole game (the passive tree, the map overlay), cinema mode, or a shop on the right side
local function covered()
  local map = modules.game_mapoverlay
  if map and map.isShown and map.isShown() then return true end
  local tree = modules.game_passivetree
  local treeWindow = tree and tree.getTreeWindow and tree.getTreeWindow()
  if alive(treeWindow) and treeWindow:isVisible() then return true end
  if ChaosCinema and ChaosCinema.isOn and ChaosCinema.isOn() then return true end
  local panels = modules.game_cinderspanels
  return panels and panels.occupied and panels.occupied('I') or false
end

local function inventoryOpen()
  local panels, d = modules.game_cinderspanels, dock()
  return panels and panels.isOpen and panels.isOpen('I') or d and d.isOpen and d.isOpen() or false
end

local function place(style, x, y, w, h)
  local a = g_ui.createWidget(style, panel)
  a:setWidth(w)
  a:setHeight(h)
  a:addAnchor(AnchorLeft, 'parent', AnchorLeft)
  a:addAnchor(AnchorTop, 'parent', AnchorTop)
  a:setMarginLeft(x)
  a:setMarginTop(y)
  return a
end

local function label(text, x, y, w, align, color, style)
  local a = place(style or 'ChaosKitCaption', x, y, w, S.SKILL)
  a:setTextAlign(align or AlignLeftCenter)
  a:setText(text)
  if color then a:setColor(color) end
  return a
end

local function openInventory()
  local panels = modules.game_cinderspanels
  if panels and panels.toggle then panels.toggle('I') end
end

local function skillRows(player)
  local rows = { { tr('Magic Level'), player:getMagicLevel(), player:getMagicLevelPercent() } }
  for i, name in ipairs({ tr('Fist Fighting'), tr('Club Fighting'), tr('Sword Fighting'), tr('Axe Fighting'),
      tr('Distance Fighting'), tr('Shielding'), tr('Fishing') }) do
    rows[#rows + 1] = { name, player:getSkillLevel(i - 1), player:getSkillLevelPercent(i - 1) }
  end
  return rows
end

local function refresh()
  local player, b = g_game.getLocalPlayer(), bag()
  if not player or not view then return end
  for id, w in pairs(view.gear) do b.updateGearSlot(w, player, id) end
  view.capacity:setText(tostring(player:getFreeCapacity()))
  view.level:setText(tostring(player:getLevel()))
  view.gold:setText(b.goldText(true))
  local c, key, loot = b.currentBag()
  -- by id and page key: a loot sends the same bag again as a new object, and the page turned to stays (O1213)
  local shown = c and c:getId() .. '/' .. tostring(key)
  if shown ~= lastBag then page, lastBag = 0, shown end
  local cells = #view.cells
  local cap = c and c:getCapacity() or 0
  local pages
  page, pages = S.page(cap, cells, page)
  local first = page * cells
  view.name:setText(c and c:getName() or tr('Backpack'))
  view.count:setText(loot and tostring(loot.size) or c and (c:getItemsCount() .. ' / ' .. cap) or '')
  view.prev:setVisible(pages > 1)
  view.next:setVisible(pages > 1)
  view.prev:setEnabled(page > 0)
  view.next:setEnabled(page + 1 < pages)
  for i, w in ipairs(view.cells) do
    local index = (loot and loot.first or first) + i - 1
    local shown = index < cap and (not loot or i <= loot.count)
    w:setVisible(shown)
    if shown then b.updateBagSlot(w, c, index) end
  end
  if view.skills then
    for i, r in ipairs(skillRows(player)) do
      local w = view.skills[i]
      w.value:setText(tostring(r[2]))
      w.name:setTooltip(tr('%s%% to the next level', tostring(100 - math.floor(r[3] or 0))))
    end
  end
end

local function turn(delta)
  page = page + delta
  refresh()
  return true
end

local function build(l)
  panel:destroyChildren()
  view = { gear = {}, cells = {} }
  local core = bag().BagPanelCore
  for row, slots in ipairs(core.EQUIP_ROWS) do
    for col, id in ipairs(slots) do
      if id > 0 then
        local w = place('FixedSideCell', (col - 1) * S.CELL, l.doll + (row - 1) * S.CELL, 32, 32)
        w:setTooltip(tr(core.SLOT_NAMES[id]))
        view.gear[id] = w
      end
    end
  end
  -- right of the equipment: level, capacity, gold
  local x, w = 3 * S.CELL + 6, S.COLS * S.CELL - 3 * S.CELL - 6
  for i, part in ipairs({ { 'level', tr('Level'), LIGHT }, { 'capacity', tr('Capacity'), LIGHT },
      { 'gold', tr('Gold'), '#e3c04f' } }) do
    label(part[2], x, l.doll + (i - 1) * 40, w, AlignRightCenter, MUTED)
    view[part[1]] = label('', x, l.doll + (i - 1) * 40 + 16, w, AlignRightCenter, part[3], 'ChaosKitLabel')
  end
  view.name = label('', 0, l.head, 100, nil, LIGHT, 'ChaosKitLabel')
  view.name:setPhantom(false)
  view.name:setTooltip(tr('Click: the whole inventory, with the pouches and the purse'))
  view.name.onClick = openInventory
  view.count = label('', 100, l.head, S.COLS * S.CELL - 100 - 44, AlignRightCenter, AMBER)
  for i, step in ipairs({ -1, 1 }) do
    local arrow = place('ChaosKitButton', S.COLS * S.CELL - 42 + (i - 1) * 21, l.head - 1, 20, 18)
    arrow:setText(step < 0 and '<' or '>')
    arrow.onClick = function() turn(step) end
    view[step < 0 and 'prev' or 'next'] = arrow
  end
  for i = 0, l.rows * S.COLS - 1 do
    view.cells[i + 1] = place('FixedSideCell', (i % S.COLS) * S.CELL, l.bag + math.floor(i / S.COLS) * S.CELL, 32, 32)
  end
  if l.skills then
    view.skills = {}
    for i, r in ipairs(skillRows(g_game.getLocalPlayer())) do
      local y = l.skills + (i - 1) * S.SKILL
      local name = label(r[1], 0, y, 150, nil, MUTED)
      name:setPhantom(false)
      view.skills[i] = { name = name, value = label('', 150, y, S.COLS * S.CELL - 150, AlignRightCenter, LIGHT) }
    end
  end
  panel:setHeight(l.height)
end

-- what stands beside the panel takes its new place
local function tellNeighbours()
  local goals = modules.game_goals
  if goals and goals.placeTracker then pcall(goals.placeTracker) end
  local notices = modules.game_chaosnotify
  if notices and notices.repositionNotifications then pcall(notices.repositionNotifications) end
end

local function setMargin(margin)
  panel:setMarginRight(margin)
  handle:setMarginRight(S.handleMargin(margin))
end

local function stopSlide()
  if slideEvent then removeEvent(slideEvent) slideEvent = nil end
end

local function rest()
  stopSlide()
  setMargin(st.out and S.EDGE or -S.WIDTH)
  panel:setVisible(st.out)
end

local function slide()
  stopSlide()
  local margins, i = S.slide(st.out), 0
  panel:show()
  local function step()
    slideEvent, i = nil, i + 1
    if not alive(panel) or not alive(handle) then return end
    if i >= #margins then return rest() end
    setMargin(margins[i])
    slideEvent = scheduleEvent(step, SLIDE_MS)
  end
  step()
end

local function drawHandle()
  handle.arrow:getChildById('glyph'):setImageClip(st.out and '0 16 16 16' or '0 0 16 16')
  handle.arrow:setTooltip(st.out and tr('Put the side panel away') or tr('Pull the side panel out: equipment, backpack and skills'))
  handle.pin:setVisible(st.out)
  handle.pin:setTooltip(st.pinned and tr('Pinned: the panel stays open.\nClick to let it close by itself.')
    or tr('Click to pin: the panel stays open.\nWithout the pin it closes when the mouse leaves it.'))
  local glyph = handle.pin:getChildById('glyph')
  glyph:setImageColor(st.pinned and AMBER or MUTED)
  glyph:setRotation(st.pinned and 0 or 45)
end

local function hide()
  if not cover then return end
  cover = nil
  stopSlide()
  if alive(panel) then panel:hide() end
  if alive(handle) then handle:hide() end
  tellNeighbours()
end

-- after a change of st: keep it, slide, draw
local function changed(was)
  g_settings.set(S.TUCKED_KEY, S.tucked(st))
  g_tooltip.hide() -- its text changes, or the button slides away from under the mouse
  update()
  if cover and was ~= st.out then slide() end
end

local function onArrow()
  local was = st.out
  S.pull(st)
  changed(was)
end

local function onPin()
  local was, pinned = st.out, not st.pinned
  S.setPinned(st, pinned, true)
  modules.client_settings.setOption('fixedPanel', pinned)
  changed(was)
end

local function makePanel(game)
  panel = g_ui.createWidget('FixedSidePanel', game)
  handle = g_ui.createWidget('FixedSideHandle', game)
  handle.arrow, handle.pin = handle:getChildById('arrow'), handle:getChildById('pin')
  local map = game:getChildById('gameMapPanel')
  for _, w in ipairs({ handle, panel }) do
    w.chaosNoMirror = true
    -- over the map, under every other piece of the game screen
    if map then game:moveChildToIndex(w, math.min(game:getChildCount(), game:getChildIndex(map) + 1)) end
    w:addAnchor(AnchorTop, 'parent', AnchorTop)
    w:addAnchor(AnchorRight, 'parent', AnchorRight)
  end
  panel.onMouseWheel = function(_, _, direction) return turn(direction == MouseWheelUp and -1 or 1) end
  handle.arrow.onClick, handle.pin.onClick = onArrow, onPin
end

-- shows, places and fills the panel, or hides it
function update()
  local root = g_ui.getRootWidget()
  local game = modules.game_interface.getRootPanel()
  local player = g_game.getLocalPlayer()
  if not game or not player or not st then return hide() end
  local screen = game:getRect()
  if not S.shows({ phone = g_app.isMobile(), online = g_game.isOnline(), width = root:getWidth(),
      height = root:getHeight(), inventory = inventoryOpen(), covered = covered() }) then
    return hide()
  end
  local mm = modules.game_minimap
  local mini = visibleRect(mm and rawget(mm, 'minimapWindow'))
  if mini then lastMini = { x = mini.x - screen.width, y = mini.y, width = mini.width, height = mini.height, of = screen.width } end
  if not mini and lastMini and lastMini.of == screen.width then
    mini = { x = lastMini.x + screen.width, y = lastMini.y, width = lastMini.width, height = lastMini.height }
  end
  local hotbar = ChaosHotbar and ChaosHotbar.getWidget and ChaosHotbar.getWidget()
  local at = S.place(screen, mini, visibleRect(root:recursiveGetChildById('chaosMenuBar')), visibleRect(hotbar))
  local l = S.layout(at.room)
  if not l then return hide() end
  local new = not alive(panel)
  if new then makePanel(game) end
  local shape = l.rows .. '/' .. tostring(l.skills)
  if new or built ~= shape then
    build(l)
    built = shape
  end
  panel:setMarginTop(at.y - screen.y)
  handle:setMarginTop(at.y - screen.y)
  handle:show()
  drawHandle()
  if not slideEvent then rest() end
  if st.out then refresh() end
  local now = S.covers(screen, at.y, st.out, st.out and l.height or handle:getHeight())
  local moved = not cover or cover.x ~= now.x
  cover = now
  if moved then tellNeighbours() end
end

-- what the panel and its tab cover while they show, for what else stands at the right edge (game_goals, game_chaosdock,
-- game_chaosnotify)
function rect() return cover end

function dockRect(mini) return S.dockRect(mini, rect()) end

-- the mouse left a panel that is not pinned: it goes back
local function watchMouse()
  if not cover or not st.out or st.pinned then return end
  local pos = g_window.getMousePosition()
  local busy = panel:containsPoint(pos) or handle:containsPoint(pos) or g_mouse.isPressed(MouseLeftButton)
  if S.leave(st, busy, TICK_MS) then changed(true) end
end

local function tick()
  tickEvent = scheduleEvent(tick, TICK_MS)
  update()
  watchMouse()
end

local function onGameStart()
  if tickEvent then removeEvent(tickEvent) end
  st = S.start(option(), g_settings.getBoolean(S.TUCKED_KEY, false))
  tickEvent = scheduleEvent(tick, TICK_MS)
end

local function onGameEnd()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  stopSlide()
  if alive(panel) then panel:destroy() end
  if alive(handle) then handle:destroy() end
  handle, cover, st = nil, nil, nil
  panel, view, built, lastBag, lastMini, page = nil, nil, nil, nil, nil, 0
end

-- base patch 0274
function onOption(id)
  if id ~= 'fixedPanel' or not g_game.isOnline() then return end
  scheduleEvent(function()
    if not st or st.pinned == option() then return end -- the pin itself set it
    local was = st.out
    S.setPinned(st, option())
    changed(was)
  end, 1)
end

function init()
  g_ui.importStyle('sidepanel')
  connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
  onGameEnd()
end
