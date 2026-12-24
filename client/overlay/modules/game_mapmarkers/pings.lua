-- The marks a party puts on the map (O1117; server signals.lua, action `ping` of extended opcode 153). Middle click on the
-- game view, on the minimap or on the full map marks the tile for the whole party (Ctrl: danger, Shift: help); without a
-- middle button Alt+click on the minimap does the same. A mark is an icon with a running ring on its tile, an arrow with the
-- distance on the edge of the view when it is further off, an icon on the minimap, and a short sound. Rules: pingmath.lua.
-- mapmarkers.lua owns the opcode, the setting (`pings`) and the minimap layer; it calls Pings.draw with it.
Pings = {}
local G = Pings
local P, M = PingMath, MapMarkerMath
local marks, views, minis = {}, {}, {}
local on, layer, map, tickEvent, sendFn, redraw = true, nil, nil, nil, nil, nil

local function alive(w) return w and not w:isDestroyed() end
local function now() return g_clock.millis() end

local function clearViews()
  for _, v in pairs(views) do for _, w in pairs(v.w) do if alive(w) then w:destroy() end end end
  views = {}
end

local function viewOf(mark)
  local v = views[mark.i]
  if v and alive(v.w.icon) then return v end
  v = { w = { ring = g_ui.createWidget('MapPingRing', layer), arrow = g_ui.createWidget('MapMarkerGameArrow', layer),
              icon = g_ui.createWidget('MapPingIcon', layer), label = g_ui.createWidget('MapMarkerGameLabel', layer) } }
  views[mark.i] = v
  return v
end

local function put(w, x, y) w:setPosition({ x = math.floor(x + 0.5), y = math.floor(y + 0.5) }) w:show() end

local function drawOne(f, mark, t)
  local kind, w = P.KINDS[mark.k], viewOf(mark).w
  local me = f.me:getPosition()
  local alpha = P.opacity(mark, t)
  local side = f.size * f.stretch
  local spot = me.z == mark.z and M.inView(mark.x - me.x, mark.y - me.y, f.vis) and MapSpot.tile(f, mark) or nil
  local hint = not spot and (M.gameIndicator(me, mark, f.vis, f.rect, false) or M.gameFloorHint(me, mark, f.vis, f.rect, false)) or nil
  w.icon:setImageSource(M.ICONS .. kind.icon)
  w.label:setColor(kind.color)
  w.label:setOpacity(alpha)
  w.icon:setOpacity(alpha)
  if spot then
    local share, ringAlpha = P.ring(mark, t)
    local d = math.max(8, math.floor(side * 1.5 * share + 0.5))
    w.ring:setSize({ width = d, height = d })
    w.ring:setImageColor(kind.color)
    w.ring:setOpacity(ringAlpha * alpha)
    put(w.ring, spot.x - d / 2, spot.y - d / 2)
    local top = spot.y - side / 2 - 12 - P.drop(mark, t)
    put(w.icon, spot.x - w.icon:getWidth() / 2, top - w.icon:getHeight() / 2 + 6)
    w.label:setText(mark.n)
    put(w.label, spot.x - w.label:getWidth() / 2, top - w.icon:getHeight() / 2 - w.label:getHeight() + 4)
    w.arrow:hide()
  elseif hint then
    w.ring:hide()
    w.arrow:setImageSource(M.ICONS .. 'party_arrow_' .. (hint.dir or 'n'))
    w.arrow:setImageColor(kind.color)
    w.arrow:setOpacity(alpha)
    if hint.kind == 'tile' then w.arrow:hide() else put(w.arrow, hint.x - 6, hint.y - 6) end
    local left = hint.side == 'left'
    local iw = w.icon:getWidth()
    put(w.icon, left and hint.x - 10 - iw or hint.x + 10, hint.y - w.icon:getHeight() / 2)
    w.label:setText(M.gameText(mark.n, hint.dist, hint.delta))
    put(w.label, left and hint.x - 14 - iw - w.label:getWidth() or hint.x + 14 + iw, hint.y - w.label:getHeight() / 2)
  else
    for _, x in pairs(w) do x:hide() end
  end
end

local function tick()
  tickEvent = nil
  local t = now()
  local had = #marks
  local left = P.prune(marks, t)
  if left ~= had and redraw then redraw() end
  local live = {}
  for _, m in ipairs(marks) do live[m.i] = true end
  for i, v in pairs(views) do
    if not live[i] then
      for _, w in pairs(v.w) do if alive(w) then w:destroy() end end
      views[i] = nil
    end
  end
  if left == 0 or not on or not alive(layer) then return end
  local f = MapSpot.frame()
  if f then for _, m in ipairs(marks) do drawOne(f, m, t) end end
  tickEvent = scheduleEvent(tick, 33)
end

-- ---------------------------------------------------------------- sending
-- mark a tile; -> true when it was asked for (the server answers with the mark itself)
function G.send(pos, kind)
  local me = g_game.getLocalPlayer()
  if not on or not me or not pos or not pos.x or pos.x <= 0 or not P.KINDS[kind or 'go'] then return false end
  if me.isPartyMember and not me:isPartyMember() then
    local tm = modules.game_textmessage
    if tm and tm.displayFailureMessage then tm.displayFailureMessage(tr('Join a party to mark the map for it.')) end
    return false
  end
  sendFn('ping', { x = pos.x, y = pos.y, z = pos.z, k = kind or 'go' })
  return true
end

local function clicked()
  return P.kindOf(g_keyboard.isCtrlPressed(), g_keyboard.isShiftPressed())
end

local function onMapRelease(self, mousePos, button)
  if not on or button ~= MouseMidButton then return false end
  local me = g_game.getLocalPlayer()
  local pos = me and P.onFloor(self:getPosition(mousePos), me:getPosition().z)
  if pos then G.send(pos, clicked()) end
  return true
end

-- the minimap's release (mapmarkers.lua onPick): -> true when it was a mark
function G.pick(minimap, mousePos, button)
  if not on or not (button == MouseMidButton or (button == MouseLeftButton and g_keyboard.isAltPressed())) then return false end
  local pos = minimap.getTilePosition and minimap:getTilePosition(mousePos)
  if pos then G.send(pos, clicked()) end
  return true
end

-- ---------------------------------------------------------------- receiving
function G.onMessage(data)
  local mark = on and P.parse(data)
  if not mark then return end
  P.add(marks, mark, now())
  local snd = modules.game_chaossound
  if snd and snd.playEvent then pcall(snd.playEvent, P.KINDS[mark.k].sound, 0) end
  if redraw then redraw() end
  if not tickEvent then tickEvent = scheduleEvent(tick, 0) end
end

-- the marks on the minimap widget; ctx = {minimap, layer, cam, rect, clamp, hits}
function G.draw(ctx)
  local used = 0
  for _, m in ipairs(on and marks or {}) do
    local pt = ctx.minimap:getTilePoint({ x = m.x, y = m.y, z = ctx.cam.z })
    if pt and not (pt.x == -1 and pt.y == -1) then
      used = used + 1
      local w = minis[used]
      if not alive(w) then
        w = g_ui.createWidget('MapPingIcon', ctx.layer)
        minis[used] = w
      end
      local _, x, y = M.edge(pt.x, pt.y, ctx.clamp, M.EDGE_MARGIN)
      w:setImageSource(M.ICONS .. P.KINDS[m.k].icon)
      put(w, x - w:getWidth() / 2, y - w:getHeight() / 2)
      w:raise()
      ctx.hits[#ctx.hits + 1] = { rect = w:getRect(), text = m.n, pos = { x = m.x, y = m.y, z = m.z } }
    end
  end
  for n = used + 1, #minis do if alive(minis[n]) then minis[n]:hide() end end
end

-- ---------------------------------------------------------------- life
function G.attach(panel)
  G.detach()
  if not alive(panel) then return end
  map = panel
  layer = g_ui.createWidget('MapMarkerGameLayer', map)
  layer:fill('parent')
  connect(map, { onMouseRelease = onMapRelease }, true)
end

function G.detach()
  if tickEvent then removeEvent(tickEvent) tickEvent = nil end
  if alive(map) then disconnect(map, { onMouseRelease = onMapRelease }) end
  clearViews()
  if alive(layer) then layer:destroy() end
  for _, w in ipairs(minis) do if alive(w) then w:destroy() end end
  marks, minis, map, layer = {}, {}, nil, nil
end

function G.setEnabled(v)
  on = v == true
  if not on then
    marks = {}
    clearViews()
  end
end

function G.init(v, send, place)
  on, sendFn, redraw = v ~= false, send, place
end

function G.count() return #marks end
