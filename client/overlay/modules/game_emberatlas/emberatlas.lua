-- Ember Atlas window (O871 phase 3): one tree over Rifts, the Waystone ladder, the Ember Descent, the Infinity Tower
-- and the pocket bosses. Server: server/data/scripts/chaos/emberatlas.lua, extended opcode 184 (JSON {action, data};
-- the tree arrives through Chaos.sendChunked, joined by ProtocolGame.registerExtendedJSONOpcode).
--   client -> server  open {tree} | alloc {id} | refund {id, pay = gold|orb} | reset {pay}
--   server -> client  hello {} (at login, only while the atlas is on) | tree {...} | state {...}
-- The Adventure > Ember Atlas card is added on the hello, so while the server keeps the atlas off nothing shows.
-- Payload fields and the pure parts: emberatlasview.lua (emberatlasview_test.lua).

local OPCODE = 184
local V = EmberAtlasView

local window
local tree, ix, world
local state, alloc = nil, {}
local zoomIndex = V.DEFAULT_ZOOM
local panX, panY = 0, 0
local selected
local nodeWidgets, linkWidgets = {}, {}
local selectRing
local dragFrom
local handlers = {}
local reported = {}
local box
local menuAdded = false
local emberOn = false -- reset on logout, since hello can precede onGameStart

local function safe(name, fn)
  return function(...)
    local ok, res = pcall(fn, ...)
    if not ok then
      if not reported[name] then
        reported[name] = true
        g_logger.warning('[emberatlas] ' .. name .. ': ' .. tostring(res))
      end
      return nil
    end
    return res
  end
end

local function send(action, data)
  if not emberOn then return end
  local protocol = g_game.getProtocolGame()
  if protocol then
    protocol:sendExtendedOpcode(OPCODE, json.encode({ action = action, data = data or {} }))
  end
end

local function zoomValue() return V.ZOOMS[zoomIndex] end
local function points() return state and tonumber(state.points) or 0 end
local function keystoneMax() return tree and tonumber(tree.keystoneMax) or 1 end

local function closeBox()
  if box then box:destroy() box = nil end
end

local function confirm(title, text, buttons)
  closeBox()
  if not displayGeneralBox then
    if buttons[1] then buttons[1].callback() end
    return
  end
  local list = { anchor = AnchorHorizontalCenter }
  for _, b in ipairs(buttons) do
    list[#list + 1] = { text = b.text, callback = function() closeBox() b.callback() end }
  end
  local cancel = function() closeBox() end
  box = displayGeneralBox(title, text, list, list[1] and list[1].callback or cancel, cancel)
end

local function setStatus(text, color)
  if not window then return end
  window.statusLabel:setText(text or '')
  window.statusLabel:setColor(color or '#9b8c77')
end

-- ---------------------------------------------------------------- the map
local function applyCanvas()
  if not window or not world then return end
  local z = zoomValue()
  local map = window.map
  panX, panY = V.clampPan(panX, panY, z, world, map:getWidth(), map:getHeight())
  local canvas = map.canvas
  canvas:setWidth(math.floor(world.w * z))
  canvas:setHeight(math.floor(world.h * z))
  canvas:setMarginLeft(panX)
  canvas:setMarginTop(panY)
end

local function styleNode(id)
  local w = nodeWidgets[id]
  local node = ix.byId[id]
  if not w or not node then return end
  local st = V.status(ix, alloc, id, points(), keystoneMax())
  w:setTooltip(V.tooltip(node, st))
  if node.k == 'start' then return end
  local f = V.frame(node.k, st, w:getWidth())
  if f then
    w:setIcon(f.source)
    w:setIconSize({ width = f.w, height = f.h })
    w:setIconOffset({ x = -math.floor((f.w - w:getWidth()) / 2), y = -math.floor((f.h - w:getHeight()) / 2) })
  end
  if st == 'alloc' or st == 'avail' then
    w:setImageColor('#ffffff')
    w:setOpacity(1)
  elseif st == 'reach' then
    w:setImageColor('#9a9090')
    w:setOpacity(1)
  else
    w:setImageColor('#6f6f6f')
    w:setOpacity(0.85)
  end
end

local function styleLinks()
  for _, entry in pairs(linkWidgets) do
    local want = 'EmberAtlasLink' .. V.linkState(ix, alloc, entry.a, entry.b)
    if entry.style ~= want then
      local g = entry.geo
      local w = g_ui.createWidget(want, window.map.canvas.links)
      w:setWidth(math.max(1, g.len))
      w:setHeight(entry.h)
      w:setMarginLeft(g.x)
      w:setMarginTop(g.y)
      w:setRotation(g.angle)
      entry.widget:destroy()
      entry.widget, entry.style = w, want
    end
  end
end

local function placeSelect()
  if not selectRing then return end
  local w = selected and nodeWidgets[selected]
  if not w then
    selectRing:setVisible(false)
    return
  end
  local s = w:getWidth() + 10
  selectRing:setSize({ width = s, height = s })
  selectRing:setMarginLeft(w:getMarginLeft())
  selectRing:setMarginTop(w:getMarginTop())
  selectRing:setVisible(true)
  selectRing:raise()
end

local updatePanel

local function pick(id)
  selected = id
  placeSelect()
  updatePanel()
end

local function buildMap()
  if not window or not ix then return end
  local canvas = window.map.canvas
  canvas.links:destroyChildren()
  canvas.nodes:destroyChildren()
  nodeWidgets, linkWidgets, selectRing = {}, {}, nil
  local z = zoomValue()
  world = V.world(ix)
  applyCanvas()
  local h = math.max(4, math.floor(12 * (0.45 + 0.55 * z) + 0.5))
  for _, p in ipairs(ix.pairs) do
    local a, b = ix.byId[p[1]], ix.byId[p[2]]
    local g = V.linkGeometry(world, a, b, z)
    local style = 'EmberAtlasLink' .. V.linkState(ix, alloc, a.i, b.i)
    local w = g_ui.createWidget(style, canvas.links)
    w:setWidth(math.max(1, g.len))
    w:setHeight(h)
    w:setMarginLeft(g.x)
    w:setMarginTop(g.y)
    w:setRotation(g.angle)
    linkWidgets[p[1] .. '-' .. p[2]] = { widget = w, style = style, a = a.i, b = b.i, geo = g, h = h }
  end
  for _, r in ipairs(tree.regions or {}) do
    local l = g_ui.createWidget('EmberAtlasRegionLabel', canvas.nodes)
    local x, y = V.regionLabelPlace(world, r, z)
    l:setMarginLeft(x)
    l:setMarginTop(y)
    l:setText(tostring(r.n or r.k))
    l:setColor(r.c or '#f0e4d0')
  end
  for _, node in ipairs(ix.list) do
    local w = g_ui.createWidget('EmberAtlasNode', canvas.nodes)
    local s = V.nodeSize(node.k, z)
    w:setSize({ width = s, height = s })
    local x, y = V.place(world, node, z)
    w:setMarginLeft(x)
    w:setMarginTop(y)
    if node.k == 'start' then
      w:setImageSource('/images/riftatlas/start')
    else
      w:setImageSource('/images/riftatlas/icons_core')
      w:setImageClip(V.iconClip(V.glyphOf(node)))
    end
    local id = node.i
    w.onClick = function() pick(id) return true end
    w.onDoubleClick = function()
      pick(id)
      allocateSelected()
      return true
    end
    nodeWidgets[id] = w
    styleNode(id)
  end
  selectRing = g_ui.createWidget('EmberAtlasSelect', canvas.nodes)
  selectRing:setVisible(false)
  placeSelect()
end

-- ---------------------------------------------------------------- the side panel
local function buildRegions()
  local list = window.regionList
  list:destroyChildren()
  for _, r in ipairs(V.regionLines(ix or V.index(nil), state)) do
    local l = g_ui.createWidget('EmberAtlasLine', list)
    l:setText(r.text)
    l:setColor(r.color)
  end
end

local function buildTotals()
  local list = window.totals
  list:destroyChildren()
  local lines = V.totalLines(state)
  if #lines == 0 then
    g_ui.createWidget('EmberAtlasLine', list):setText(tr('Nothing allocated yet. First completions in any region earn points.'))
    return
  end
  for _, t in ipairs(lines) do
    local l = g_ui.createWidget('EmberAtlasLine', list)
    l:setText(t.text)
    if t.head then l:setColor('#e3c04f') end
  end
end

updatePanel = function()
  if not window then return end
  local p = window.nodePanel
  local node = selected and ix and ix.byId[selected]
  local goldText, orbText = V.refundLabels(state)
  p.refundGold:setText(goldText)
  p.refundOrb:setText(orbText)
  if not node then
    p.nodeName:setText(tr('No node selected'))
    p.nodeKind:setText('')
    p.nodeText:setText(tr('Click a node on the map to see what it does.'))
    p.nodeStatus:setText('')
    p.allocButton:setEnabled(false)
    p.refundGold:setEnabled(false)
    p.refundOrb:setEnabled(false)
    return
  end
  p.nodeName:setText(tostring(node.n))
  p.nodeName:setColor((node.k == 'keystone' and '#f07a66') or ((node.k == 'notable' or node.k == 'junction') and '#e3c04f') or '#f0e4d0')
  p.nodeKind:setText(V.kindLine(node))
  p.nodeText:setText(table.concat(node.t or {}, '\n'))
  local okA, whyA = V.canAllocate(ix, alloc, node.i, points(), keystoneMax())
  local okR = V.canRefund(ix, alloc, node.i)
  if node.k == 'start' then
    p.nodeStatus:setText('')
  elseif alloc[node.i] then
    p.nodeStatus:setText(okR and tr('Allocated.') or tr('Allocated. Other nodes depend on it.'))
  else
    p.nodeStatus:setText(okA and tr('Can be allocated.') or V.reasonText(whyA))
  end
  p.allocButton:setEnabled(okA and true or false)
  p.refundGold:setEnabled(okR and true or false)
  p.refundOrb:setEnabled(okR and true or false)
end

local function render()
  if not window or not state then return end
  window.pointsPlate.pointsValue:setText(V.pointsLine(state))
  window.earnedLabel:setText(V.earnedLine(state))
  window.resetButton:setText(V.resetLabel(state))
  window.resetButton:setEnabled(next(alloc) ~= nil)
  for id in pairs(nodeWidgets) do styleNode(id) end
  styleLinks()
  buildRegions()
  buildTotals()
  updatePanel()
end

-- ---------------------------------------------------------------- actions (called from the .otui)
function allocateSelected()
  if not selected or not ix then return end
  local node = ix.byId[selected]
  if not node or not V.canAllocate(ix, alloc, node.i, points(), keystoneMax()) then return end
  local id = node.i
  if node.k == 'keystone' then
    confirm(tr('Allocate a keystone'), tr('%s\n\n%s\n\nYou can hold only %d keystone at a time. Allocate it?', node.n,
      table.concat(node.t or {}, '\n'), keystoneMax()),
      { { text = tr('Allocate'), callback = function() send('alloc', { id = id }) end }, { text = tr('Cancel'), callback = function() end } })
    return
  end
  send('alloc', { id = id })
end

function refundSelected(pay)
  if not selected or not ix or not V.canRefund(ix, alloc, selected) then return end
  local node = ix.byId[selected]
  local r = state and state.refund or {}
  local price = pay == 'orb' and string.format('%d %s', tonumber(r.orbs) or 1, tostring(state and state.orb or 'orb'))
    or tr('%s gold', V.short(r.gold))
  local id = selected
  confirm(tr('Refund a node'), tr('Refund %s for %s? The point comes back.', node.n, price),
    { { text = tr('Refund'), callback = function() send('refund', { id = id, pay = pay }) end },
      { text = tr('Cancel'), callback = function() end } })
end

function resetAll()
  if not state or next(alloc) == nil then return end
  local r = state.reset or {}
  if r.free then
    confirm(tr('Reset the atlas'), V.resetQuestion(state),
      { { text = tr('Reset'), callback = function() send('reset', { pay = 'gold' }) end },
        { text = tr('Cancel'), callback = function() end } })
    return
  end
  confirm(tr('Reset the atlas'), V.resetQuestion(state),
    { { text = tr('Pay gold'), callback = function() send('reset', { pay = 'gold' }) end },
      { text = tr('Pay orbs'), callback = function() send('reset', { pay = 'orb' }) end },
      { text = tr('Cancel'), callback = function() end } })
end

function zoom(dir)
  if not ix then return end
  local old = zoomValue()
  zoomIndex = V.zoomStep(zoomIndex, dir)
  local z = zoomValue()
  panX, panY = panX * z / old, panY * z / old
  buildMap()
end

function center()
  if not ix then return end
  panX, panY = V.panTo(world or V.world(ix), ix.byId[ix.start] or { x = 0, y = 0 }, zoomValue())
  applyCanvas()
end

function show()
  if not emberOn or not window then return end
  window:show()
  window:raise()
  window:focus()
  send('open', { tree = tree == nil })
end

function hide()
  closeBox()
  if window then window:hide() end
end

function toggle()
  if not window then return end
  if window:isVisible() then hide() else show() end
end

-- ---------------------------------------------------------------- messages
local function addMenu()
  if menuAdded then return end
  local top = modules.client_chaos_topbar
  local api = top and top.ChaosTopBar
  if api and api.addEntry then
    menuAdded = pcall(api.addEntry, 'adventure',
      { text = 'Ember Atlas', icon = 'dungeons', modules = { 'game_emberatlas' }, fns = { 'toggle' }, unless = function() return not emberOn end })
  end
end

local function onMessage(_, opcode, msg)
  if opcode ~= OPCODE or type(msg) ~= 'table' then return end
  local d = type(msg.data) == 'table' and msg.data or {}
  if msg.action == 'hello' then
    emberOn = true
    addMenu()
    local top = modules.client_chaos_topbar
    if top and top.ChaosTopBar then pcall(top.ChaosTopBar.refresh) end
  elseif msg.action == 'tree' then
    tree = d
    ix = V.index(tree)
    world = V.world(ix)
    center()
    buildMap()
    render()
  elseif msg.action == 'state' then
    state = d
    alloc = V.allocSet(state)
    if d.msg and d.msg ~= '' then
      setStatus(tostring(d.msg), '#e3c04f')
    elseif d.first then
      setStatus(V.firstLine(state), '#5fb35a')
    end
    render()
  end
end

-- for other modules and tests
function getState()
  return { nodes = ix and #ix.list or 0, points = points(), visible = window and window:isVisible() or false,
    zoom = zoomValue(), selected = selected }
end

function inject(msg)
  onMessage(nil, OPCODE, msg)
end

local function onGameStart()
  tree, ix, world, state, alloc, selected = nil, nil, nil, nil, {}, nil
  if window then
    window.map.canvas.links:destroyChildren()
    window.map.canvas.nodes:destroyChildren()
  end
  nodeWidgets, linkWidgets, selectRing = {}, {}, nil
end

local function onGameEnd()
  emberOn = false
  hide()
end

local function setupDrag()
  local map = window.map
  map.onDragEnter = function(_, pos)
    dragFrom = { x = pos.x, y = pos.y, px = panX, py = panY }
    return true
  end
  map.onDragMove = function(_, pos)
    if not dragFrom then return false end
    panX = dragFrom.px + pos.x - dragFrom.x
    panY = dragFrom.py + pos.y - dragFrom.y
    applyCanvas()
    return true
  end
  map.onDragLeave = function()
    dragFrom = nil
    return true
  end
  map.onMouseWheel = function(_, _, dir)
    zoom(dir == MouseWheelUp and 1 or -1)
    return true
  end
end

function init()
  local ok, ui = pcall(g_ui.displayUI, 'emberatlas')
  if ok and ui then
    window = ui
    window:hide()
    setupDrag()
    updatePanel()
  else
    g_logger.warning('[emberatlas] window not loaded: ' .. tostring(ui))
  end
  handlers.game = { onGameStart = safe('start', onGameStart), onGameEnd = safe('end', onGameEnd) }
  ProtocolGame.registerExtendedJSONOpcode(OPCODE, safe('opcode', onMessage))
  connect(g_game, handlers.game)
  if g_game.isOnline() then onGameStart() end
end

function terminate()
  emberOn = false
  disconnect(g_game, handlers.game)
  pcall(ProtocolGame.unregisterExtendedJSONOpcode, OPCODE)
  closeBox()
  if window then window:destroy() window = nil end
  tree, ix, state, handlers = nil, nil, nil, {}
  nodeWidgets, linkWidgets = {}, {}
end
