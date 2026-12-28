-- The edge of the protection zone near every waypoint and teleport (O1256, owner 2026-12-28: "sempre mostre até onde vai a pz
-- perto de cada waypoint/tp"): a pale green line on the floor, under creatures and items, always on (the option "Place labels
-- and marks" does not switch it off). The client cannot tell a protection zone tile, so it asks the server for the squares
-- round the player on opcode 129 (placemarks.lua hands over the answers); an old server never answers and nothing is drawn.
-- How: one floor widget per edge tile (Tile:setFloorWidget, base patch 0078) with a border on the sides where the zone ends,
-- like game_telegraph. A tile has one floor widget: a boss mark takes the tile and gives the line back; a stain or a
-- footprint that was there first keeps it until it is gone. Rules: pzborderlogic.lua (pzborder_test.lua runs this file on a
-- fake engine).
local L = PzBorderLogic

PzBorder = {}
local B = PzBorder
local state = L.newState()
local cells = {} -- 'x,y,z' -> {w, tile, mask, width}

local function alive(w)
  return w ~= nil and not w:isDestroyed()
end

function B.supported()
  return Tile ~= nil and type(Tile.setFloorWidget) == 'function' and type(Tile.getFloorWidget) == 'function'
end

local function release(key)
  local c = cells[key]
  cells[key] = nil
  if not alive(c.w) then return end
  if c.tile:getFloorWidget() == c.w then
    c.tile:removeFloorWidget() -- destroys the widget
  else
    c.w:destroy() -- a boss mark holds the tile: it finds the line gone and puts nothing back
  end
end

function B.clear()
  for key in pairs(cells) do release(key) end
end

function B.reset()
  B.clear()
  state = L.newState()
end

local function paint(w, mask, width)
  local up, right, down, left = L.sides(mask)
  w:setBackgroundColor(L.FILL)
  w:setBorderWidthTop(up and width or 0)
  w:setBorderWidthRight(right and width or 0)
  w:setBorderWidthBottom(down and width or 0)
  w:setBorderWidthLeft(left and width or 0)
  w:setBorderColorTop(L.LINE)
  w:setBorderColorRight(L.LINE)
  w:setBorderColorBottom(L.LINE)
  w:setBorderColorLeft(L.LINE)
end

local function ensure(key, t, z, width, spr)
  local tile = g_map.getTile({ x = t.x, y = t.y, z = z })
  if not tile then return end
  local held = tile:getFloorWidget()
  local c = cells[key]
  if not (c and alive(c.w)) then
    if held then return end -- a stain, a footprint, an aura: tried again at the next pass
    local size, ml, mt = L.box(spr)
    local w = g_ui.createWidget('UIWidget')
    w:resize(size, size)
    w:setMarginLeft(ml)
    w:setMarginTop(mt)
    w:setPhantom(true)
    c = { w = w }
    cells[key] = c
  end
  if c.mask ~= t.mask or c.width ~= width then
    c.mask, c.width = t.mask, width
    paint(c.w, t.mask, width)
  end
  if not held then tile:setFloorWidget(c.w) end
  c.tile = tile
end

-- env = {range, tilePx, spriteSize, send(msg)}
function B.tick(pos, env)
  if not B.supported() then return end
  local ask = L.ask(state, pos, env.range, g_clock.millis())
  if ask then env.send(ask) end
  local width = L.lineWidth(env.tilePx, env.spriteSize)
  local keep = {}
  for _, t in ipairs(L.visible(state, pos, env.range)) do
    local key = L.key(t.x, t.y, pos.z)
    keep[key] = true
    ensure(key, t, pos.z, width, env.spriteSize)
  end
  for key in pairs(cells) do
    if not keep[key] then release(key) end
  end
end

function B.onAnswer(data)
  L.answer(state, data, g_clock.millis())
end

function B.count()
  local n = 0
  for _ in pairs(cells) do n = n + 1 end
  return n
end
